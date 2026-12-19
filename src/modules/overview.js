// 01 Overview: live Karnataka snapshot, data freshness, alerts, map preview and saved plans.
// Every number is read from the Scenario Workspace engine at its baseline (event "ev:workspace-ready");
// nothing here is computed independently or hard-coded.
const STORE = "voltplan.scenarioWorkspace.v1";
const fmt = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(v) ? "unknown" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }

const calm = () => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
// count is [number, decimals]: the figure counts up to the engine value once (landing motion, design system p.24); instant when motion is reduced
function kpi(label, value, unit, note, nature, priority, count) {
  const a = el("article", `ds-kpi${priority ? " is-priority" : ""}`);
  const b = el("b"), num = el("span", null, value); b.append(num); if (unit) b.append(el("small", null, unit));
  const n = el("small", null, note); n.title = note; // the note is clamped on the landing; the full text stays one hover away
  a.append(el("span", null, label), b, n, el("span", `ds-nature${nature === "observed" ? " is-observed" : ""}`, nature));
  if (count && Number.isFinite(count[0]) && !calm()) countUp(num, count[0], count[1]);
  return a;
}
function countUp(node, to, d) {
  const t0 = performance.now(), dur = 900, ease = (x) => 1 - Math.pow(1 - x, 3);
  const step = (t) => { const k = Math.min(1, (t - t0) / dur); node.textContent = fmt(to * ease(k), d); if (k < 1) requestAnimationFrame(step); };
  requestAnimationFrame(step);
}

// Decorative dashed contours (design system p.21 #2): concentric wobbling rings around three centres, deterministic, not a map.
function drawContours(svgEl) {
  if (!svgEl) return;
  const NS = "http://www.w3.org/2000/svg", W = 1600, H = 900;
  svgEl.setAttribute("viewBox", `0 0 ${W} ${H}`); svgEl.setAttribute("preserveAspectRatio", "xMidYMid slice");
  const centres = [[1180, 330, 11, 1.3], [260, 760, 8, 2.1], [760, 120, 6, 3.4]], paths = [];
  for (const [cx, cy, rings, seed] of centres) for (let k = 1; k <= rings; k++) {
    const r = 46 * k + 14 * Math.sin(seed * k), pts = [];
    for (let i = 0; i <= 96; i++) { const a = (i / 96) * Math.PI * 2, w = 1 + 0.16 * Math.sin(3 * a + seed + k * .35) + 0.09 * Math.sin(5 * a - seed * 1.7) + 0.05 * Math.sin(9 * a + k);
      pts.push(`${(cx + Math.cos(a) * r * w * 1.25).toFixed(1)},${(cy + Math.sin(a) * r * w * .82).toFixed(1)}`); }
    const p = document.createElementNS(NS, "path"); p.setAttribute("d", `M${pts.join("L")}Z`); if (k % 4 === 0) p.setAttribute("class", "is-index"); paths.push(p);
  }
  svgEl.replaceChildren(...paths);
  // contours drift up to 12 px with scroll (parallax 0.2), only while the landing is on screen
  if (calm()) return;
  let ticking = false;
  addEventListener("scroll", () => { if (ticking) return; ticking = true; requestAnimationFrame(() => { ticking = false; const y = scrollY; if (y < innerHeight * 1.2) svgEl.style.transform = `translateY(${-Math.min(12, y * 0.2).toFixed(1)}px)`; }); }, { passive: true });
}

function renderRecent(host) {
  let saved = null; try { saved = JSON.parse(localStorage.getItem(STORE) || "null"); } catch { saved = null; }
  const list = (saved && saved.scenarios) || [];
  host.replaceChildren(...(list.length ? list.slice(-4).reverse().map((s) => { const li = el("li"); li.append(el("span", null, s.name), el("span", null, `${s.at.slice(0, 10)} · ${s.kpis ? `${fmt(s.kpis.sitesPlanned)} sites` : ""}`)); return li; })
    : [el("li", null, "None saved yet. Save a plan from the workspace top bar.")]));
}

export function initOverview(hero, previews) {
  if (!hero) return;
  const kpis = hero.querySelector("[data-snapshot-kpis]"), asof = hero.querySelector("[data-snapshot-asof]");
  const fresh = hero.querySelector("[data-snapshot-freshness]"), alerts = hero.querySelector("[data-snapshot-alerts]");
  // on the one-screen landing the map sheet sits beside the phases strip, so look in both
  const find = (sel) => (previews && previews.querySelector(sel)) || hero.querySelector(sel);
  const recent = find("[data-recent-plans]"), mapHost = find("[data-map-preview]");
  drawContours(hero.querySelector("[data-ld-contours]"));
  const caveatSummary = hero.querySelector("[data-caveat-summary]");
  if (recent) renderRecent(recent);
  document.addEventListener("ev:plans-changed", () => recent && renderRecent(recent));
  document.addEventListener("ev:workspace-ready", (e) => {
    const d = e.detail, s = d.snapshot;
    asof.textContent = `Baseline · registrations through ${d.registrationsThrough}`;
    kpis.replaceChildren(
      kpi("EVs registered", fmt(s.fleetNow), "", `Battery EVs registered in Karnataka to ${d.registrationsThrough} (VAHAN, since 2003; no deregistration data)`, "observed", false, [s.fleetNow, 0]),
      kpi("Listed public charging sites", fmt(s.listedSites), "", `${fmt(s.carSites)} car-capable (${fmt(s.dcSites)} with DC). Listed, not verified operational (BEE, OCM, OSM)`, "observed", false, [s.listedSites, 0]),
      kpi("Highway length within DC spacing", fmt(100 * s.corridorCompliance, 1), "%", `of ${fmt(s.corridorKm)} km NH/SH within ${s.spacingKm} km of a listed DC site`, "derived", false, [100 * s.corridorCompliance, 1]),
      kpi("Estimated coverage gap", fmt(s.normSites), "sites", `additional car-capable sites implied by the highway (${fmt(s.corridorSites)}) and town-grid (${fmt(s.urbanSites)}) norms`, "derived · estimate", true, [s.normSites, 0]));
    fresh.textContent = `Data as of: registrations through ${d.registrationsThrough} · engine config ${d.configHash} · ${s.peopleBeyondShare === null ? "" : `${fmt(100 * s.peopleBeyondShare, 1)}% of people (WorldPop 2025 estimate) live beyond ${s.accessKm} km road-equivalent of a car-capable listed site`}`;
    alerts.replaceChildren(...d.alerts.map((t) => { const li = el("li"); li.append(el("i", null, "!"), el("span", null, t)); return li; }));
    if (caveatSummary) caveatSummary.textContent = `${d.alerts.length} things these numbers don’t show`;
    if (mapHost && d.mapSnapshot) {
      // the map paints after its first resize, which can come after this event: retry for up to 10 s
      const tryShot = (n) => { const url = d.mapSnapshot();
        if (url) { const img = el("img"); img.src = url; img.alt = "Snapshot of the Scenario Workspace map: district units coloured by the current metric with the planned sites (analytical layers only; the street map is not part of the snapshot)"; mapHost.replaceChildren(img); }
        else if (n < 40) setTimeout(() => tryShot(n + 1), 250); };
      tryShot(0);
    }
  });
  document.addEventListener("ev:workspace-error", (e) => { asof.textContent = "Engine unavailable"; kpis.replaceChildren(el("p", "ds-loading", `The engine bundle could not be loaded (${e.detail}). Indicators are unavailable, not zero.`)); });
}
