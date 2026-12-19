// Single data source for every module. The built site (scripts/build_site.py) ships one database file,
// voltplan-data.js, which defines window.VOLTPLAN_DB = { sha256: {...}, files: { "outputs/...": "<file text>" } }.
// Without it (developing against the repo with scripts/serve_local.py) the same paths are fetched from outputs/.
const DB = globalThis.VOLTPLAN_DB;
const key = (url) => url.replace(/^\.?\//, "");

// Same contract as fetch(): callers keep their r.ok checks and r.json() calls.
export async function dbFetch(url) {
  if (!DB) return fetch(url);
  const text = DB.files[key(url)];
  if (text === undefined) return { ok: false, status: 404, json: async () => { throw new Error(`${url} is not in voltplan-data.js`); }, text: async () => "" };
  return { ok: true, status: 200, json: async () => JSON.parse(text), text: async () => text };
}

// Embedded pages (the two charger maps) load inside their iframe when scrolled near, never as separate tabs.
function mountFrame(frame) {
  const url = key(frame.dataset.dbSrc);
  if (!DB) { frame.src = url; return; }
  const html = DB.files[url];
  frame.srcdoc = html === undefined ? "<p style=\"font:14px sans-serif;padding:16px\">This map is missing from voltplan-data.js. Rebuild the site with scripts/build_site.py.</p>" : html;
}

export function initEmbeddedContent(root = document) {
  const frames = [...root.querySelectorAll("iframe[data-db-src]")];
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) { io.unobserve(e.target); mountFrame(e.target); } }), { rootMargin: "600px" });
    frames.forEach((f) => io.observe(f));
  } else frames.forEach(mountFrame);

  root.querySelectorAll("[data-fullscreen]").forEach((btn) => btn.addEventListener("click", () => {
    const frame = root.querySelector(btn.dataset.fullscreen);
    if (!frame) return;
    if (!frame.srcdoc && !frame.getAttribute("src")) mountFrame(frame);
    (frame.requestFullscreen || frame.webkitRequestFullscreen)?.call(frame);
  }));

  // Audit files download from the database instead of opening raw files in a new page.
  root.querySelectorAll("a[data-db-download]").forEach((a) => a.addEventListener("click", (event) => {
    if (!DB) return; // dev: the plain link already points at the file
    const text = DB.files[key(a.getAttribute("href"))];
    if (text === undefined) return;
    event.preventDefault();
    const type = a.dataset.dbDownload.endsWith(".csv") ? "text/csv" : "application/json";
    const link = Object.assign(document.createElement("a"), { href: URL.createObjectURL(new Blob([text], { type })), download: a.dataset.dbDownload });
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }));
}
