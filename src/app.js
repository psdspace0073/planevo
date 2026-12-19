import { initEvidenceModule } from "./modules/evidence.js";
import { initDemandModule } from "./modules/demand.js";
import { initGapAnalysisModule } from "./modules/gap-analysis.js";
import { initScenarioWorkspace } from "./modules/scenario-workspace.js";
import { initChargerCounts } from "./modules/charger-counts.js";
import { initOverview } from "./modules/overview.js";
import { initEmbeddedContent } from "./data-store.js";
import { initDesignShell } from "./modules/ds-shell.js";
import { initPageViews } from "./modules/page-views.js";
// On hold (kept for later evaluation, not mounted): bee-inventory.js, site-selection.js and the two stand-alone map iframes.

const nav = document.querySelector("#site-nav");
const menuButton = document.querySelector(".menu-toggle");
menuButton.addEventListener("click", () => {
  const open = menuButton.getAttribute("aria-expanded") !== "true";
  menuButton.setAttribute("aria-expanded", String(open));
  nav.classList.toggle("open", open);
});
nav.querySelectorAll("a").forEach((link) => link.addEventListener("click", () => {
  menuButton.setAttribute("aria-expanded", "false");
  nav.classList.remove("open");
}));
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && nav.classList.contains("open")) { nav.classList.remove("open"); menuButton.setAttribute("aria-expanded", "false"); menuButton.focus(); } });

// Current section in the top bar (underline tab, design system p.12)
const sections = ["home", "scenario-workspace", "evidence-data"].map((id) => document.getElementById(id)).filter(Boolean);
if ("IntersectionObserver" in window) {
  const io = new IntersectionObserver((entries) => {
    entries.filter((e) => e.isIntersecting).forEach((e) => nav.querySelectorAll("[data-nav]").forEach((a) => a.setAttribute("aria-current", String(a.dataset.nav === e.target.id))));
  }, { rootMargin: "-45% 0px -50% 0px" });
  sections.forEach((s) => io.observe(s));
}

// Stay where the officer was after a reload (this tab only): scroll position and open panels. The workspace restores its own view state
// (tab, selection, expanded map, map zoom) in scenario-workspace.js. The browser's own scroll restore runs before the sections have
// loaded and lands in the wrong place, so it is turned off and the position is restored once the content is there.
const PAGE_STORE = "voltplan.page.v1";
if ("scrollRestoration" in history) history.scrollRestoration = "manual";
const pageSaved = (() => { try { return JSON.parse(sessionStorage.getItem(PAGE_STORE) || "null") || {}; } catch { return {}; } })();
const savePage = () => { try { sessionStorage.setItem(PAGE_STORE, JSON.stringify({ scrollY: Math.round(scrollY), open: [...document.querySelectorAll("main details[open][id], main details[open][data-advanced]")].map((d) => d.id || "[data-advanced]") })); } catch { /* storage blocked */ } };
addEventListener("pagehide", savePage); addEventListener("beforeunload", savePage); document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") savePage(); });
for (const id of pageSaved.open || []) { const d = id === "[data-advanced]" ? null : document.getElementById(id); if (d && d.tagName === "DETAILS") d.open = true; }
let userScrolled = false; for (const ev of ["wheel", "touchstart", "keydown", "mousedown"]) addEventListener(ev, () => { userScrolled = true; }, { once: true, passive: true });
const restoreScroll = () => { if (!(pageSaved.scrollY > 0)) return; let n = 0;
  const go = () => { if (userScrolled) return; const room = document.documentElement.scrollHeight - innerHeight; scrollTo(0, Math.min(pageSaved.scrollY, room)); if (room < pageSaved.scrollY && n++ < 20) setTimeout(go, 150); };
  go(); setTimeout(go, 600); setTimeout(go, 1500); };
document.addEventListener("ev:workspace-ready", () => { if (pageSaved.open && pageSaved.open.includes("[data-advanced]")) { const a = document.querySelector("[data-advanced]"); if (a) a.open = true; } requestAnimationFrame(restoreScroll); }, { once: true });
document.addEventListener("ev:workspace-error", () => requestAnimationFrame(restoreScroll), { once: true });

initOverview(document.querySelector("#home"), document.querySelector("#overview-previews"));
initChargerCounts(document.querySelector("#charger-counts"));
initEvidenceModule(document.querySelector("#evidence-module"));
initDemandModule(document.querySelector("#demand-module"));
initGapAnalysisModule(document.querySelector("#gap-analysis-module"));
initPageViews();
  initDesignShell(); // before the workspace, so its loader and listeners are in place when the engine is ready
initScenarioWorkspace(document.querySelector("#scenario-workspace"));
initEmbeddedContent(document);
