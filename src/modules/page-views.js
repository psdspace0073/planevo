// Three pages in one document: the landing page, the Scenario Workspace and Evidence & Data. The site stays one file that opens
// from disk (see README "Self-contained site"), so the pages are views switched by the URL hash rather than separate HTML files.
// Between views a navy curtain rises, the line illustration draws in (design system p.25 Storyboard B: ground, charger, skyline at
// 40%, car, copper scooter last, staggered 120 ms), the view swaps underneath and the curtain lifts away (after the Endel manifesto).
const VIEWS = { workspace: "scenario-workspace", evidence: "evidence-data", roadmap: "scalability-roadmap", welcome: "welcome" };
const TITLES = { welcome: "EV Infra Karnataka", landing: "Overview", workspace: "Scenario workspace", roadmap: "Scalability roadmap", evidence: "Evidence & data" };
const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
export const viewOf = (el) => (el?.closest?.(`#${VIEWS.workspace}`) ? "workspace" : el?.closest?.(`#${VIEWS.evidence}`) ? "evidence" : el?.closest?.(`#${VIEWS.roadmap}`) ? "roadmap" : el?.closest?.(`#${VIEWS.welcome}`) ? "welcome" : "landing");
// no hash (or an unknown one) opens the landing page; #home is the Overview
const viewOfHash = (hash) => { const t = hash.length > 1 ? document.getElementById(decodeURIComponent(hash.slice(1))) : null; return t ? viewOf(t) : "welcome"; };

const SCENE = `<svg class="ds-lineart pv-art" viewBox="0 0 640 140" aria-hidden="true" focusable="false">
  <path pathLength="1" d="M0 128H640"/>
  <path pathLength="1" d="M60 128V70h40v58M68 70V58h24v12M80 84v18M73 92h14"/>
  <path pathLength="1" d="M300 40h30v88h-30zM340 70h40v58h-40zM390 20h24v108h-24zM424 58h36v70h-36zM470 84h50v44h-50z" class="ds-lineart-faint"/>
  <path pathLength="1" d="M150 128c0-14 6-24 22-26l22-16h54l26 16c14 2 20 12 20 26M180 128a12 12 0 1 0 24 0M252 128a12 12 0 1 0 24 0M100 98c20 0 30 8 50 10"/>
  <path pathLength="1" class="ds-lineart-copper" d="M540 128a10 10 0 1 0 20 0M600 128a10 10 0 1 0 20 0M556 118h50l-8-22h-20M578 96l-8 22M598 96h10"/>
</svg>`;

// Transition scene, full width in the line style of the Endel manifesto: thin light strokes on navy, a dense skyline behind. Draw order
// follows Storyboard B (ground, charger, skyline at 40% with the car, copper scooter last); then the cable lets go and the car drives off.
const P = (d) => `<path pathLength="1" d="${d}"/>`;
const CURTAIN_SCENE = `<svg class="ds-lineart pv-art" viewBox="0 0 1440 310" preserveAspectRatio="xMidYMax meet" aria-hidden="true" focusable="false">
  <g class="pv-s-sky">${[
    "M70 110a40 40 0 1 0 80 0a40 40 0 1 0-80 0",
    "M20 300V230h70v70M90 300V250h40v50M32 245h14M32 260h14M32 275h14M60 245h14M60 260h14",
    "M680 300L700 150L720 300M672 170h56M676 190h48M688 240h24M684 270h32M700 150v-14M688 240l20 30M712 240l-20 30",
    "M1240 300L1260 150L1280 300M1232 170h56M1236 190h48M1248 240h24M1260 150v-14",
    "M672 170Q952 236 1232 170M728 190Q1008 252 1288 190",
    "M780 300V140h70v160M792 160h16M822 160h16M792 180h16M822 180h16M792 200h16M822 200h16M792 220h16M822 220h16M792 240h16",
    "M815 140v-28l-24-18M815 112l-12-28M815 112v-32M815 112l12-28M815 112l24-18",
    "M860 300V190h56v110M872 210h32M872 230h32M872 250h32",
    "M930 300V110l25-30l25 30V300M955 80V50M944 130v140M955 130v140M966 130v140",
    "M995 300V170h80v130M1007 190h20M1047 190h20M1007 210h20M1047 210h20M1007 230h20",
    "M1090 300V220h40v80M1110 220v-20M1096 196a14 14 0 0 0 28 0M1086 170a34 34 0 0 1 48 0M1074 156a52 52 0 0 1 72 0",
    "M1372 60a34 34 0 1 0 22 58a26 26 0 1 1-22-58z",
  ].map(P).join("")}</g>
  <g class="pv-s-ground">${P("M0 300H1440")}</g>
  <g class="pv-s-charger">${[
    "M210 300V170q0-10 10-10h60q10 0 10 10V300M228 182h44v34h-44zM252 226l-10 18h12l-8 18M290 210h8v30h-8",
    "M150 300V230h22v70M155 242h12",
  ].map(P).join("")}</g>
  <g class="pv-s-cable">${P("M298 236c22 0 18 40 48 28")}</g>
  <g class="pv-car"><g class="pv-s-car">${[
    "M340 286c0-22 8-34 30-38l40-34q8-6 18-6h84q10 0 18 6l40 30c24 3 36 14 36 40",
    "M340 286h34a18 18 0 0 1 36 0h128a18 18 0 0 1 36 0h32",
    "M378 286a14 14 0 1 0 28 0a14 14 0 1 0-28 0M542 286a14 14 0 1 0 28 0a14 14 0 1 0-28 0",
    "M418 246l22-26h40v26zM492 220h28l26 26h-54zM590 258h8",
  ].map(P).join("")}</g></g>
  <g class="pv-s-scooter ds-lineart-copper">${[
    "M1176 288a12 12 0 1 0 24 0a12 12 0 1 0-24 0M1250 288a12 12 0 1 0 24 0a12 12 0 1 0-24 0",
    "M1200 280h52l-10-34h-24M1226 246l-12 34M1242 246l6-14h14M1196 262h28",
  ].map(P).join("")}</g>
</svg>`;
const SUBTITLES = { welcome: "Plan public EV charging before the shortage arrives", landing: "Karnataka’s chargers, planned before the shortage arrives", workspace: "Where the state runs short, what the money buys and when to decide", roadmap: "From Karnataka to a national platform", evidence: "Every source, with its coverage, units and known limits" };

let current = null, busy = Promise.resolve(), curtain;

function show(view, target, focus = true) {
  current = view; document.documentElement.dataset.page = view;
  document.querySelectorAll("[data-nav]").forEach((a) => a.setAttribute("aria-current", String(viewOfHash(a.getAttribute("href")) === view && (view !== "landing" || a.dataset.nav === "home"))));
  window.dispatchEvent(new Event("resize")); // the map and grid measured nothing while hidden
  if (target && target.id !== VIEWS[view] && target.id !== "home") origScroll.call(target, { block: "start" });
  else window.scrollTo(0, 0);
  const head = document.getElementById((view === "landing" ? document.getElementById("home") : document.getElementById(VIEWS[view]))?.getAttribute("aria-labelledby") || "");
  if (head && focus) { head.tabIndex = -1; head.focus({ preventScroll: true }); }
}

async function transition(view, target) {
  if (current === null) return show(view, target);
  curtain.querySelector(".pv-title").textContent = TITLES[view]; curtain.querySelector(".pv-sub").textContent = SUBTITLES[view];
  const art = curtain.querySelector(".pv-art"); art.classList.remove("is-drawn"); void art.getBoundingClientRect(); art.classList.add("is-drawn");
  curtain.hidden = false; curtain.className = "pv-curtain is-in";
  await wait(2700); // plays under reduced motion too, at the owner's request; 3 s in all: empty screen, scene draws in, car drives out (timeline in design-system.css .pv-s-*)
  show(view, target);
  curtain.className = "pv-curtain is-out";
  await wait(300);
  curtain.hidden = true; curtain.className = "pv-curtain";
}

export function goView(view, target, push) {
  if (push) history.pushState(null, "", `#${target?.id || (view === "landing" ? "home" : VIEWS[view])}`);
  busy = busy.then(() => (view === current ? (target ? origScroll.call(target, { block: "start", behavior: reduced() ? "auto" : "smooth" }) : null) : transition(view, target)));
  return busy;
}

const origScroll = Element.prototype.scrollIntoView;
export function initPageViews() {
  curtain = Object.assign(document.createElement("div"), { className: "pv-curtain", hidden: true, innerHTML: `<div class="pv-head"><p class="pv-title"></p><p class="pv-sub"></p></div>${CURTAIN_SCENE}` });
  curtain.setAttribute("aria-hidden", "true"); document.body.append(curtain);
  const hero = document.getElementById("home");
  if (hero && !hero.querySelector(".pv-art")) { (hero.querySelector("#overview-previews") || hero.lastElementChild).insertAdjacentHTML("beforebegin", SCENE); requestAnimationFrame(() => hero.querySelector(".pv-art").classList.add("is-drawn")); } // Storyboard B on landing load
  // Anything that scrolls an element of another view into sight (command bar, decision notice, map buttons) switches view first.
  Element.prototype.scrollIntoView = function (...a) { const v = viewOf(this); if (current && v !== current) { goView(v, this, true); return; } return origScroll.apply(this, a); };
  addEventListener("hashchange", () => { const t = document.getElementById(decodeURIComponent(location.hash.slice(1))); goView(t ? viewOf(t) : "welcome", t); });
  // header menu under Scenario Workspace: open the workspace, then the section (a button is pressed, anything else is scrolled to)
  document.querySelectorAll("[data-ws-go]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); a.blur();
    goView("workspace", null, location.hash !== "#scenario-workspace").then(() => { const n = document.querySelector(`#scenario-workspace ${a.dataset.wsGo}`); if (!n) return;
      if (n.tagName === "BUTTON") { n.scrollIntoView({ block: "center", behavior: reduced() ? "auto" : "smooth" }); if (n.getAttribute("aria-expanded") !== "true") n.click(); } // scroll first: a click may re-render (detach) the button
      else n.scrollIntoView({ block: "start", behavior: reduced() ? "auto" : "smooth" }); }); }));
  show(viewOfHash(location.hash), document.getElementById(decodeURIComponent(location.hash.slice(1))), false);
}
