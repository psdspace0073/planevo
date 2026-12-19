import { dbFetch } from "../data-store.js";
const DEMAND_URL = "/outputs/web/observed_demand.json";

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function svg(tag, attrs = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, String(value)));
  return node;
}

function formatNumber(value) {
  return value === null || value === undefined ? "Not published" : Number(value).toLocaleString();
}

function renderMonthlyChart(container, months) {
  const width = 920;
  const height = 300;
  const margin = { top: 20, right: 24, bottom: 42, left: 76 };
  const chartWidth = width - margin.left - margin.right;
  const chartHeight = height - margin.top - margin.bottom;
  const values = months.map((month) => month.published_bev_sum).filter((value) => value !== null);
  const max = Math.max(1, ...values) * 1.08;
  const x = (index) => margin.left + (index / Math.max(1, months.length - 1)) * chartWidth;
  const y = (value) => margin.top + chartHeight - (value / max) * chartHeight;
  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-labelledby": "demand-chart-title demand-chart-desc" });
  chart.append(svg("title", { id: "demand-chart-title" }));
  chart.querySelector("title").textContent = "Monthly published battery-electric registration values";
  const desc = svg("desc", { id: "demand-chart-desc" });
  desc.textContent = "Sum of nonblank RTO-level S26 values. Amber points indicate months with missing source rows or unpublished EV components.";
  chart.append(desc);

  for (let tick = 0; tick <= 4; tick += 1) {
    const value = (max * tick) / 4;
    const tickY = y(value);
    chart.append(svg("line", { x1: margin.left, y1: tickY, x2: width - margin.right, y2: tickY, class: "demand-gridline" }));
    const label = svg("text", { x: margin.left - 10, y: tickY + 4, "text-anchor": "end", class: "demand-axis-label" });
    label.textContent = Math.round(value).toLocaleString();
    chart.append(label);
  }
  chart.append(svg("line", { x1: margin.left, y1: margin.top + chartHeight, x2: width - margin.right, y2: margin.top + chartHeight, class: "demand-axis" }));

  const segments = [];
  let segment = [];
  months.forEach((month, index) => {
    if (month.published_bev_sum === null) {
      if (segment.length) segments.push(segment);
      segment = [];
    } else {
      segment.push(`${segment.length ? "L" : "M"} ${x(index)} ${y(month.published_bev_sum)}`);
    }
  });
  if (segment.length) segments.push(segment);
  segments.forEach((path) => chart.append(svg("path", { d: path.join(" "), class: "demand-line" })));

  months.forEach((month, index) => {
    if (month.published_bev_sum === null) return;
    const point = svg("circle", {
      cx: x(index),
      cy: y(month.published_bev_sum),
      r: month.publication_gaps_present ? 4.4 : 3.2,
      class: `demand-point${month.publication_gaps_present ? " has-gaps" : ""}`,
      tabindex: 0,
      role: "img",
      "aria-label": `${month.month_end_date}: ${formatNumber(month.published_bev_sum)} published registrations; ${month.rto_months_without_source_rows} RTO-months absent and ${month.rto_months_with_unpublished_bev_component} with an unpublished EV component`,
    });
    const title = svg("title");
    title.textContent = `${month.month_end_date} · ${formatNumber(month.published_bev_sum)} published value sum · ${month.rto_months_without_source_rows} RTO-months without source rows · ${month.rto_months_with_unpublished_bev_component} RTO-months with an unpublished BEV component`;
    point.append(title);
    chart.append(point);
  });

  months.forEach((month, index) => {
    if (!month.month_end_date.endsWith("-01-31") && !month.month_end_date.endsWith("-01-30") && !month.month_end_date.endsWith("-01-29")) return;
    const label = svg("text", { x: x(index), y: height - 12, "text-anchor": "middle", class: "demand-axis-label" });
    label.textContent = month.month_end_date.slice(0, 4);
    chart.append(label);
  });
  container.replaceChildren(chart);
}

export async function initDemandModule(root) {
  if (!root) return;
  const loading = root.querySelector("[data-demand-loading]");
  const content = root.querySelector("[data-demand-content]");
  try {
    const response = await dbFetch(DEMAND_URL);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    loading.hidden = true;
    content.hidden = false;

    root.querySelector("#demand-period").textContent = `Observed registration records · ${data.time_coverage.first_month} to ${data.time_coverage.latest_available_month}`;
    root.querySelector("#demand-definition").textContent = `${data.source.bev_definition}. These are registration flows, not active fleet stock.`;
    // The statewide trend chart and gap log were removed from the portal (Portion 1); the annual RTO comparison remains.
    const set = (sel, text) => { const node = root.querySelector(sel); if (node) node.textContent = text; };
    const latest = data.statewide_monthly[data.statewide_monthly.length - 1];
    set("#demand-latest-month", latest.month_end_date);
    set("#demand-latest-value", formatNumber(latest.published_bev_sum));
    set("#demand-latest-coverage", `${latest.rto_months_with_source_rows} of ${latest.rto_count} RTO-months have source rows; ${latest.rto_months_with_unpublished_bev_component} have at least one unpublished EV component.`);
    set("#demand-2026-label", data.time_coverage.calendar_year_2026_status);
    const chartHost = root.querySelector("#demand-chart");
    if (chartHost) renderMonthlyChart(chartHost, data.statewide_monthly);
    const missingBody = root.querySelector("#demand-missing-rows");
    if (missingBody) {
      const missingRows = data.publication_gaps.missing_rto_month_observations.filter((row) => row.reasons.some((reason) => reason.startsWith("No S24 source rows")));
      set("#demand-gap-summary", `View ${missingRows.length} RTO-months with no source rows`);
      missingRows.forEach((row) => {
        const tr = document.createElement("tr");
        tr.append(el("td", "", row.month_end_date), el("td", "", `${row.rto_code} · ${row.rto_name}`), el("td", "demand-gap-text", row.reasons.join("; ")));
        missingBody.append(tr);
      });
    }

    const years = [...new Set(data.annual_rto.map((row) => row.year))].sort((a, b) => b - a);
    const yearSelect = root.querySelector("#demand-year");
    years.forEach((year) => {
      const option = el("option", "", String(year));
      option.value = String(year);
      if (year === years[0]) option.textContent += " · partial";
      yearSelect.append(option);
    });
    const rtoSelect = root.querySelector("#demand-rto");
    const rtos = [...new Map(data.annual_rto.map((row) => [row.rto_code, row.rto_name])).entries()].sort((a, b) => Number(a[0].slice(2)) - Number(b[0].slice(2)));
    rtos.forEach(([code, name]) => {
      const option = el("option", "", `${code} · ${name}`);
      option.value = code;
      rtoSelect.append(option);
    });

    const rows = root.querySelector("#demand-rto-rows");
    const resultCount = root.querySelector("#demand-rto-count");
    const search = root.querySelector("#demand-rto-search");
    const selectedDetail = root.querySelector("#demand-rto-detail");
    const renderRtos = () => {
      const year = Number(yearSelect.value);
      const selectedCode = rtoSelect.value;
      const query = search.value.trim().toLowerCase();
      const filtered = data.annual_rto
        .filter((row) => row.year === year)
        .filter((row) => !selectedCode || row.rto_code === selectedCode)
        .filter((row) => !query || `${row.rto_code} ${row.rto_name}`.toLowerCase().includes(query))
        .sort((a, b) => (b.published_bev_sum ?? -1) - (a.published_bev_sum ?? -1));
      rows.replaceChildren();
      filtered.forEach((row) => {
        const tr = document.createElement("tr");
        const label = el("button", "demand-rto-select", `${row.rto_code} · ${row.rto_name}`);
        label.type = "button";
        label.addEventListener("click", () => {
          rtoSelect.value = row.rto_code;
          renderRtos();
        });
        const nameCell = document.createElement("td");
        nameCell.append(label);
        tr.append(nameCell);
        const valueCell = el("td", "demand-number", formatNumber(row.published_bev_sum));
        const coverageCell = el("td", "", `${row.months_with_published_bev}/${row.months_in_source_period}`);
        const gapCell = el("td", row.coverage_status === "publication gaps" ? "demand-gap-text" : "", `${row.months_without_source_rows} no-source · ${row.months_without_published_bev} no-BEV`);
        tr.append(valueCell, coverageCell, gapCell);
        rows.append(tr);
      });
      resultCount.textContent = `${filtered.length} RTO${filtered.length === 1 ? "" : "s"} · ${year}${year === 2026 ? " partial" : ""}`;
      selectedDetail.textContent = selectedCode
        ? `Showing ${selectedCode}. ${filtered[0]?.months_with_unpublished_bev_component ?? 0} month(s) have an unpublished Electric(BOV) or Pure EV component; missing values are not treated as zero.`
        : "Select an RTO row or use the RTO selector. Annual sums include only nonblank published S26 values; missing months and labels are shown separately.";
    };
    [yearSelect, rtoSelect].forEach((control) => control.addEventListener("change", renderRtos));
    search.addEventListener("input", renderRtos);
    renderRtos();
  } catch (error) {
    loading.textContent = `Observed demand data could not load (${error.message}). Serve the project with python3 -m http.server 8000.`;
  }
}
