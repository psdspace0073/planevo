// Browser QA for the self-contained site in dist/: opens it by double-click (file://) and over HTTP and checks that
// every module renders from voltplan-data.js, both maps load inside the page, nothing is fetched from outputs/,
// and nothing opens a separate page.   node scripts/qa_site.mjs     (build first: python scripts/build_site.py)
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { spawn } from "node:child_process";
import { launch } from "./cdp.mjs";

const OUT = process.env.QA_OUT || "outputs/site_qa"; // QA_OUT: a new folder instead of replacing existing screenshots
mkdirSync(OUT, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const TILE_HOSTS = ["tiles.stadiamaps.com"]; // BEE map street tiles; where Stadia cannot authorise, a built-in road map is drawn

async function serveDist(port) {
  const py = process.platform === "win32" ? "python" : "python3";
  // the project server (HTTP/1.1, threaded); python -m http.server resets parallel requests for large files on Windows
  const proc = spawn(py, ["-c", `import sys; sys.path.insert(0, "scripts"); from pathlib import Path; from serve_local import make_server; make_server(${port}, root=Path("dist").resolve()).serve_forever()`], { stdio: "ignore" });
  for (let i = 0; i < 60; i++) { await sleep(150); if (await fetch(`http://127.0.0.1:${port}/`).then((r) => r.ok).catch(() => false)) return proc; }
  proc.kill(); throw new Error("dist server did not start");
}

async function audit(label, url, port, { expectProvider, args = [], tolerateTileErrors = false } = {}) {
  const b = await launch({ port, width: 1500, height: 950, args });
  const checks = [];
  const check = (name, ok, detail = "") => { checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"}  [${label}] ${name}${detail ? ` — ${detail}` : ""}`); };
  try {
    await b.goto(url);
    await b.waitFor("document.readyState === 'complete' && !!window.VOLTPLAN_DB", 60000);
    await b.waitFor("document.querySelector('#scenario-workspace').__sw?.state?.out", 60000);

    // every module: loading note hidden, no "could not load" text
    const modules = await b.evaluate(`[...document.querySelectorAll('[class*=module-load-note],[data-evidence-loading],[data-demand-loading],[data-bee-loading],[data-gap-loading],[data-site-loading],[data-finance-loading],[data-pe-loading]')]
      .map((n) => ({ attr: [...n.attributes].map((a) => a.name).find((a) => a.endsWith('-loading')) || n.className, hidden: n.hidden || n.offsetParent === null, text: n.textContent.trim().slice(0, 90) }))`);
    for (const m of modules) check(`module ${m.attr} loaded`, m.hidden && !/could not load/i.test(m.text), m.hidden ? "" : m.text);

    // maps: scroll each into view; it must load inside its frame from the database
    for (const id of ["bee-map-frame", "charging-map-frame"]) {
      // Portion 1: both stand-alone map frames are on hold (not mounted); the Scenario Workspace map is the primary map
      if (!(await b.evaluate(`!!document.getElementById('${id}')`))) { check(`${id} on hold (not mounted)`, true, "held by Portion 1 decision"); continue; }
      await b.evaluate(`document.getElementById('${id}').scrollIntoView({block:'center'})`);
      await b.waitFor(`(document.getElementById('${id}').srcdoc || '').length > 1000`, 20000).catch(() => {});
      await sleep(2500);
      const f = await b.evaluate(`(() => { const fr = document.getElementById('${id}'); const d = fr.contentDocument; return { srcdoc: fr.srcdoc.length, src: fr.getAttribute('src'), title: d?.title || '', drawn: d ? d.querySelectorAll('canvas, svg path, svg circle, .leaflet-marker-icon').length : 0, hasData: !!d?.getElementById('map-data') }; })()`);
      check(`${id} loads inside the page from the database`, f.srcdoc > 1000 && !f.src && f.hasData && f.drawn > 0, `srcdoc ${(f.srcdoc / 1e6).toFixed(2)} MB, ${f.drawn} drawn elements, "${f.title}"`);
      if (id === "bee-map-frame") {
        const status = "JSON.parse(document.getElementById('bee-map-frame').contentDocument.getElementById('basemap-status').textContent || '{}')";
        await b.waitFor(`${status}.loaded > 0 || !!${status}.skipped`, 30000).catch(() => {});
        const st = await b.evaluate(status);
        const doc = "document.getElementById('bee-map-frame').contentDocument";
        const note = await b.evaluate(`${doc}.getElementById('basemap-note').hidden`);
        const credit = await b.evaluate(`${doc}.getElementById('attribution').textContent`);
        const ok = expectProvider === "stadia" ? st.loaded > 0 && st.failed === 0 && !st.skipped && credit.includes("Stadia Maps")
          : st.skipped === expectProvider && credit.includes("built-in road map");
        check(`BEE map background: ${expectProvider === "stadia" ? "Stadia street tiles" : "built-in road map (" + expectProvider + ")"}`, ok && note, `${JSON.stringify(st)} | ${credit}`);
      }
      writeFileSync(`${OUT}/${label}_${id}.png`, await b.screenshot());
    }

    // links: nothing on the page may open another page of this site
    const links = await b.evaluate(`[...document.querySelectorAll('a[href]')].map((a) => ({ href: a.getAttribute('href'), target: a.target, dl: a.dataset.dbDownload || '' }))`);
    const internalPages = links.filter((l) => !l.href.startsWith('#') && !/^https?:/.test(l.href) && !l.dl && !l.href.startsWith('blob:'));
    check("no link opens a separate page of the site", internalPages.length === 0, internalPages.map((l) => l.href).join(", "));
    check("no internal link opens a new tab", links.filter((l) => l.target === '_blank' && !/^https?:/.test(l.href)).length === 0);
    // Portion 1: the two charger-map frames are held, so full-screen buttons follow the frames actually mounted
    const frames = await b.evaluate("['bee-map-frame', 'charging-map-frame'].filter((id) => document.getElementById(id)).length");
    check("map fullscreen buttons match the mounted map frames", (await b.evaluate("document.querySelectorAll('[data-fullscreen]').length")) === frames, `${frames} frames mounted`);
    const dl = await b.evaluate("[...document.querySelectorAll('a[data-db-download]')].map((a) => a.dataset.dbDownload)");
    check("any audit download is served from the database", dl.every((f) => !!f), `${dl.length} download links`);

    // top-bar navigation targets in-page sections
    const hrefs = await b.evaluate(`Object.fromEntries([...document.querySelectorAll('.ds-nav a[href]')].filter((a) => !!document.querySelector(a.getAttribute('href'))).map((a) => [a.textContent.trim(), a.getAttribute('href')]))`);
    const navAll = await b.evaluate(`[...document.querySelectorAll('.ds-nav a[href]')].length`); // Portion 1 top bar replaced the mega-menu; only links whose target section exists
    check("every top-bar link opens a section on this page", Object.keys(hrefs).length >= 3 && Object.keys(hrefs).length === navAll && Object.values(hrefs).every((h) => h.startsWith("#")), JSON.stringify(hrefs));

    // scenario workspace recalculates from the database bundle
    const before = await b.evaluate("document.querySelector('#scenario-workspace').__sw.kpis()");
    await b.evaluate("document.querySelector('#scenario-workspace').__sw.setParam('plan.budget', 10000)");
    await sleep(1500);
    const after = await b.evaluate("document.querySelector('#scenario-workspace').__sw.kpis()");
    check("scenario workspace recalculates", JSON.stringify(before) !== JSON.stringify(after));
    await b.evaluate("document.getElementById('scenario-workspace').scrollIntoView()");
    await sleep(800);
    writeFileSync(`${OUT}/${label}_scenario_workspace.png`, await b.screenshot());
    await b.evaluate("window.scrollTo(0,0)"); await sleep(500);
    writeFileSync(`${OUT}/${label}_home.png`, await b.screenshot());

    // network: nothing from outputs/, every request local except the optional basemap tiles
    const resources = await b.evaluate(`(() => { const all = [...performance.getEntriesByType('resource')]; for (const fr of document.querySelectorAll('iframe')) { try { all.push(...fr.contentWindow.performance.getEntriesByType('resource')); } catch {} } return all.map((r) => r.name); })()`);
    const fromOutputs = resources.filter((r) => r.includes("/outputs/"));
    const own = /^https?:/.test(url) ? new URL(url).host : "";
    const external = [...new Set(resources.filter((r) => /^https?:/.test(r)).map((r) => new URL(r).host).filter((h) => h !== own))];
    check("no request reaches outputs/ (all data from voltplan-data.js)", fromOutputs.length === 0, fromOutputs.slice(0, 3).join(", "));
    check("only external hosts are the basemap tile servers", external.every((h) => TILE_HOSTS.includes(h)), external.join(", ") || "none");

    const errors = tolerateTileErrors ? b.errors.filter((e) => !e.includes(TILE_HOSTS[0])) : b.errors;
    check("no JavaScript or load errors", errors.length === 0, errors.slice(0, 3).join(" | "));
    const tileErrors = b.errors.length - errors.length; // Stadia's 401 answers on a domain it rejects (expected there)
    return { label, url, checks, tile_errors: tileErrors, external_hosts: external };
  } finally { await b.close(); }
}

const fileUrl = pathToFileURL(resolve("dist/index.html")).href;
const server = await serveDist(8766);
const results = [];
try {
  // with a Stadia key built into dist/ (outputs/maps/basemap_config.js) the street tiles load from disk as well
  const keyBuiltIn = readFileSync("dist/voltplan-data.js", "utf8").includes("EVINFRA_BASEMAP_CONFIG={stadiaApiKey:");
  results.push(await audit("file", fileUrl, 9341, { expectProvider: keyBuiltIn ? "stadia" : "origin_without_key" }));
  results.push(await audit("http", "http://127.0.0.1:8766/", 9342, { expectProvider: "stadia" }));
  // a public domain not registered with Stadia: Stadia rejects it, the map must switch to its built-in road map
  results.push(await audit("unregistered-domain", "http://voltplan-qa.test:8766/", 9343,
    { expectProvider: keyBuiltIn ? "stadia" : "stadia_rejected_domain", args: ["--host-resolver-rules=MAP voltplan-qa.test 127.0.0.1"], tolerateTileErrors: true }));
} finally { server.kill(); }
const failed = results.flatMap((r) => r.checks.filter((c) => !c.ok).map((c) => `[${r.label}] ${c.name}`));
writeFileSync(`${OUT}/site_qa_report.json`, JSON.stringify({ results, failed }, null, 1));
console.log(`\n${results.reduce((n, r) => n + r.checks.filter((c) => c.ok).length, 0)}/${results.reduce((n, r) => n + r.checks.length, 0)} checks passed; Stadia rejections: ${results.map((r) => `${r.label} ${r.tile_errors}`).join(", ")}`);
process.exit(failed.length ? 1 : 0);
