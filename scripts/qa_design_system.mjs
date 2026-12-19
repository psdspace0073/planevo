// Browser QA: EV Infra Master UI/UX Design System compliance and the design-system components (ds-shell.js).
//   node scripts/qa_design_system.mjs  -> outputs/overhaul/design_system/ (qa_design_system.json + screenshots)
// Measures the rendered page (colours against the palette, contrast, type sizes, fonts, touch targets) at 1440, 1024 and 375 px
// and exercises the command bar, scenario switch, map table, waterfall, scale-up tiles, FAQ and the "View data" toggles.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "overhaul", "design_system"); mkdirSync(OUT, { recursive: true });
const report = { started: new Date().toISOString(), checks: [], audit: {} }, check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` · ${JSON.stringify(detail).slice(0, 400)}` : ""}`); };
const srv = await startServer(8873), b = await launch({ port: 9473, width: 1440, height: 1000 }), W = "document.querySelector('#scenario-workspace')";
const shot = async (name) => writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64"));
const key = async (k, mods = 0, code) => { for (const type of ["keyDown", "keyUp"]) await b.send("Input.dispatchKeyEvent", { type, key: k, code: code || k, modifiers: mods, windowsVirtualKeyCode: k.length === 1 ? k.toUpperCase().charCodeAt(0) : 0, text: type === "keyDown" && !mods && k.length === 1 ? k : undefined }); };
const PAGE_FN = `(() => {
  const PAL = { navy:"#101827", graphite:"#1D2B3D", steel:"#344B66", cobalt:"#4B78B8", copper:"#D98558", mist:"#E9EEF3", cloud:"#F5F7FA", white:"#FFFFFF", silver:"#D4DCE5", ink:"#182536", slate:"#657487", success:"#648C7A", warning:"#D6A04B", critical:"#C65D5D", info:"#5B83B8", c100:"#DCE6F3", c200:"#B4C9E6", c300:"#6F95CC", c600:"#3F67A0", c700:"#34588C", c800:"#2B4A77", cu100:"#F6E1D5", cu700:"#A65A33", s300:"#8A98AB", s600:"#5B6A7D", su700:"#4F7262", w700:"#8C6420", cr700:"#A94848", black:"#000000" };
  const hex = (h) => [1,3,5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const palRGB = Object.entries(PAL).map(([k, h]) => [k, hex(h)]);
  const parse = (s) => { const m = s.match(/rgba?\\(([^)]+)\\)/); if (!m) return null; const p = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const dist = (c, p) => Math.hypot(c.r - p[0], c.g - p[1], c.b - p[2]);
  const near = (c) => palRGB.reduce((best, [k, p]) => { const d = dist(c, p); return d < best[1] ? [k, d] : best; }, ["", 1e9]);
  const lum = (c) => { const f = (v) => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(c.r) + .7152 * f(c.g) + .0722 * f(c.b); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
  const blend = (fg, bg) => ({ r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a), a: 1 });
  const bgOf = (el) => { let stack = []; for (let e = el; e; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.backgroundImage && cs.backgroundImage !== "none" && !/^radial-gradient/.test(cs.backgroundImage)) return null; /* the hover fill ellipse sits off the button at rest */ /* text over imagery or gradients is not measured */ const c = parse(cs.backgroundColor); if (c && c.a > 0) { stack.push(c); if (c.a >= 1) break; } } let base = { r: 255, g: 255, b: 255, a: 1 }; for (const c of stack.reverse()) base = blend(c, base); return base; };
  const vis = (el) => { const r = el.getBoundingClientRect(), cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none" && +cs.opacity > 0; };
  const all = [...document.querySelectorAll("body *")].filter(vis);
  const tiny = [], offPal = {}, fonts = {}, smallDisplay = [], contrast = [], targets = [], radii = {};
  const desc = (e) => (e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + (e.className && typeof e.className === "string" ? "." + e.className.trim().split(/\\s+/).slice(0, 2).join(".") : "")).slice(0, 70);
  for (const e of all) {
    const cs = getComputedStyle(e);
    for (const prop of ["color", "backgroundColor", "borderTopColor"]) { if (prop === "borderTopColor" && parseFloat(cs.borderTopWidth) === 0) continue; const c = parse(cs[prop]); if (!c || c.a === 0) continue; const [k, d] = near(c); if (d > 18) { const key = cs[prop]; (offPal[key] ||= { n: 0, near: k, d: Math.round(d), ex: desc(e), prop }).n++; } }
    const fam = cs.fontFamily.split(",")[0].replace(/"/g, "").trim(); fonts[fam] = (fonts[fam] || 0) + 1;
    const ownText = [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    const fs = parseFloat(cs.fontSize), fw = +cs.fontWeight;
    if (/Space Grotesk/i.test(cs.fontFamily.split(",")[0]) && ownText && fs < 18) smallDisplay.push(desc(e) + " " + fs + "px");
    if (ownText && fs < 11 && !e.closest("svg")) tiny.push(desc(e.parentElement) + " > " + desc(e) + " " + fs + "px");
    if (ownText) { const fg = parse(cs.color), bg = bgOf(e); if (fg && bg) { const r = ratio(blend(fg, bg), bg), large = fs >= 24 || (fs >= 18.66 && fw >= 700); if (r < (large ? 3 : 4.5)) contrast.push({ el: desc(e), ratio: +r.toFixed(2), fs, text: e.textContent.trim().slice(0, 40) }); } }
    if (e.matches("button, a[href], input:not([type=hidden]), select, [role=button], [role=tab]")) { const r = e.getBoundingClientRect(); if (!e.closest('svg, .sw-map, table, p, li') && !e.matches('.sw-info-btn') && (r.height < 24 || (r.height < 32 && !e.matches("a:not([class])")))) targets.push(desc(e) + " " + Math.round(r.width) + "x" + Math.round(r.height)); }
    const rad = cs.borderTopLeftRadius; if (rad !== "0px") radii[rad] = (radii[rad] || 0) + 1;
  }
  const sortCount = (o) => Object.fromEntries(Object.entries(o).sort((a, b) => b[1].n - a[1].n || b[1] - a[1]));
  return { url: location.hash, visible: all.length, fontsLoaded: { inter: [...document.fonts].some((f) => f.family.replace(/"/g, "") === "Inter" && f.status === "loaded"), grotesk: [...document.fonts].some((f) => f.family.replace(/"/g, "") === "Space Grotesk" && f.status === "loaded") }, fonts, offPalette: Object.entries(offPal).sort((a, b) => b[1].n - a[1].n).slice(0, 40), offPaletteTotal: Object.values(offPal).reduce((s, v) => s + v.n, 0), tiny: tiny.slice(0, 20), tinyCount: tiny.length, smallDisplay: smallDisplay.slice(0, 30), smallDisplayCount: smallDisplay.length, contrast: contrast.sort((a, b) => a.ratio - b.ratio).slice(0, 40), contrastCount: contrast.length, smallTargets: targets.slice(0, 40), smallTargetCount: targets.length, radii: Object.entries(radii).sort((a, b) => b[1] - a[1]).slice(0, 15), hScroll: document.documentElement.scrollWidth > innerWidth + 1, scrollWidth: document.documentElement.scrollWidth, innerWidth };
})()`;
try {
  await b.goto("http://127.0.0.1:8873/index.html");
  await b.waitFor(`${W}.dataset.ready === 'true'`, 120000); await b.sleep(1500); await b.evaluate("document.fonts.ready.then(() => true)");
  const a = report.audit.desktop = await b.evaluate(PAGE_FN);
  check("fonts: Inter and Space Grotesk load from public/fonts", a.fontsLoaded.inter && a.fontsLoaded.grotesk, a.fontsLoaded);
  check("type: no visible HTML text below 11 px", a.tinyCount === 0, a.tiny);
  check("type: Space Grotesk never below 18 px", a.smallDisplayCount === 0, a.smallDisplay);
  check("type: no serif or Arial text", !a.fonts.Georgia && !a.fonts["Times New Roman"] && !a.fonts.Arial, a.fonts);
  check("colour: text, fills and borders on the brand palette (<= 2% off)", a.offPaletteTotal <= 0.02 * a.visible * 3, { total: a.offPaletteTotal, top: a.offPalette.slice(0, 8) });
  check("contrast: text pairs meet WCAG AA (<= 10 residual, e.g. over imagery)", a.contrastCount <= 10, a.contrast.slice(0, 10));
  check("targets: controls at least 32 px on desktop (<= 10 residual)", a.smallTargetCount <= 10, a.smallTargets.slice(0, 15));
  check("layout: no sideways scroll at 1440 px", !a.hScroll);
  // top bar
  check("top bar: search reads 'Search'; no scenario switch, as-of date or Copilot link", await b.evaluate(`document.querySelector('.ds-search-btn').textContent.includes('Search') && !document.querySelector('.ds-search-btn kbd, [data-scenario], [data-ds-asof], [data-ds-copilot]')`));
  check("top bar: breadcrumb starts at Karnataka", /^Karnataka/.test(await b.evaluate("document.querySelector('.ds-crumb').textContent")));
  const due = await b.evaluate(`(() => { const d = new Date(), soon = new Date(d.getFullYear(), d.getMonth() + 1, 1).toISOString().slice(0, 7); return ${W}.__sw.state.out.shortage.rows.filter((r) => r.shortage.car.decision === 'now' || (r.shortage.car.decision && r.shortage.car.decision <= soon)).length; })()`);
  const notice = await b.evaluate("(document.querySelector('.ds-notice b') || {}).textContent || ''");
  check("decision notification: shown exactly when a unit's decision date is due", due ? new RegExp(`in ${due} district unit`).test(notice) : !notice, { due, notice });
  if (notice) { await b.evaluate("[...document.querySelectorAll('.ds-notice button')].find((x) => /Snooze/.test(x.textContent)).click()"); check("decision notification: Snooze 7 days hides it and is remembered", await b.evaluate("!document.querySelector('.ds-notice') && +localStorage.getItem('voltplan.decisionSnooze.v1') > Date.now() + 6 * 864e5")); }
  // command bar
  await b.evaluate("document.activeElement && document.activeElement.blur()"); await key("k", 2, "KeyK"); await b.sleep(300);
  check("command bar: Ctrl+K opens it, focused, with Go to and Actions groups", await b.evaluate(`!!document.querySelector('.ds-cmd') && document.activeElement.classList.contains('ds-cmd-input') && [...document.querySelectorAll('.ds-cmd-group')].map((g) => g.textContent).join() === 'Go to,Actions'`));
  await b.evaluate(`(() => { const i = document.querySelector('.ds-cmd-input'); i.value = 'mysuru'; i.dispatchEvent(new Event('input')); })()`); await b.sleep(150);
  const items = await b.evaluate(`[...document.querySelectorAll('.ds-cmd-item')].map((x) => x.textContent)`);
  check("command bar: typing finds a district unit and offers Ask Copilot", items.some((t) => /Mysuru.*District unit/i.test(t)) && items.some((t) => /^Ask Copilot: mysuru/.test(t)), items);
  await shot("01_command_bar");
  await key("Escape", 0, "Escape"); await b.sleep(200);
  check("command bar: Esc closes it", !(await b.evaluate("!!document.querySelector('.ds-cmd')")));
  // map table
  await b.evaluate(`document.querySelector('[data-map-table-toggle]').click()`); await b.sleep(300);
  const rows = await b.evaluate(`document.querySelectorAll('#ds-map-table tbody tr').length`), units = await b.evaluate(`${W}.__sw.state.out.shortage.rows.length`);
  check("map: View as table lists every district unit", rows === units && rows > 0, { rows, units });
  await b.evaluate(`document.querySelector('#ds-map-table tbody tr:nth-child(3)').click()`); await b.sleep(800);
  check("map: selecting a table row selects that unit", (await b.evaluate(`${W}.__sw.state.focus`)) === 2);
  // charts
  check("charts: every chart toggle reads View data", await b.evaluate(`[...document.querySelectorAll('[data-table-toggle]')].every((x) => /^(View|Hide) data$/.test(x.textContent))`));
  // waterfall, tiles, FAQ
  const wf = await b.evaluate(`[...document.querySelectorAll('.ds-wf-col')].map((c) => c.querySelector('b').textContent)`);
  check("waterfall: four steps, last one unknown (never zero)", wf.length === 4 && wf[3] === "unknown" && !wf.slice(0, 3).includes("unknown"), wf);
  check("scale-up: 28 state tiles, only Karnataka live", await b.evaluate(`document.querySelectorAll('.ds-tile').length === 28 && [...document.querySelectorAll('.ds-tile.is-live')].map((t) => t.textContent).join() === 'KA'`));
  await b.evaluate(`document.querySelectorAll('.ds-faq-list summary')[0].click()`); await b.evaluate(`document.querySelectorAll('.ds-faq-list summary')[1].click()`); await b.sleep(100);
  check("FAQ: one answer open at a time", await b.evaluate(`document.querySelectorAll('.ds-faq-list details[open]').length === 1`));
  await b.evaluate("document.querySelector('#listed-to-usable').scrollIntoView()"); await b.sleep(400); await shot("02_listed_to_usable");
  await b.evaluate("document.querySelector('#scale-up').scrollIntoView()"); await b.sleep(1600); await shot("03_closing_bands");
  // keyboard
  await key("?", 0, "Slash"); await b.sleep(200);
  check("keyboard: ? shows the shortcut list", await b.evaluate("!!document.querySelector('.ds-keys')"));
  await key("Escape", 0, "Escape");
  await key("3", 0, "Digit3"); await b.sleep(3600); // page views: the curtain transition (about 3 s since the owner's 14 Dec change) runs before the page is shown
  check("keyboard: 3 goes to Evidence & data", await b.evaluate(`document.documentElement.dataset.page === 'evidence' && Math.abs(document.querySelector('#evidence-data').getBoundingClientRect().top) < 120`), await b.evaluate(`[document.documentElement.dataset.page, document.querySelector('#evidence-data').getBoundingClientRect().top, location.hash, document.activeElement?.tagName]`));
  check("no page errors", !b.errors.length, b.errors.slice(0, 5));
  await b.evaluate("scrollTo(0, 0)"); await b.sleep(300); await shot("04_desktop_top");
  for (const [name, w, hgt] of [["tablet", 1024, 900], ["mobile", 375, 800]]) {
    await b.send("Emulation.setDeviceMetricsOverride", { width: w, height: hgt, deviceScaleFactor: 1, mobile: name === "mobile" }); await b.sleep(1500);
    const r = report.audit[name] = await b.evaluate(PAGE_FN);
    check(`layout: no sideways scroll at ${w} px`, !r.hScroll, r.scrollWidth);
    await b.evaluate("scrollTo(0, 0)"); await b.sleep(300); await shot(`05_${name}`);
  }
} catch (e) { check("run completed", false, String(e && e.stack || e)); }
finally { report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_design_system.json"), JSON.stringify(report, null, 1)); console.log(`${report.passed}/${report.total}`); await b.close(); srv.close?.(); process.exit(report.passed === report.total ? 0 : 1); }
