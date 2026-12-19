// Street base map under the analytical map. The provider is a config entry, so it can be replaced without touching the
// analytical layers. Tiles are drawn on their own canvas below the analytical canvas, so pixel reads of the analytical
// canvas (colour audit, snapshots) never meet cross-origin images. Web Mercator tiles are placed by projecting each
// tile's corner lat/lon through the caller's projection (the engine's equirectangular km plane): the projection is
// separable in lat and lon, so each tile maps exactly onto an axis-aligned rectangle at its corners.
// Falls back to "unavailable" (the caller draws its built-in base) on file:// without a key, on refusal, or offline.

export const PROVIDERS = {
  stadia_smooth: {
    label: "Stadia Maps · Alidade Smooth",
    url: "https://tiles.stadiamaps.com/tiles/alidade_smooth/{z}/{x}/{y}.png",
    maxZoom: 20,
    credit: [["Stadia Maps", "https://stadiamaps.com/"], ["OpenMapTiles", "https://openmaptiles.org/"], ["OpenStreetMap", "https://www.openstreetmap.org/copyright"]],
    key: () => (globalThis.EVINFRA_BASEMAP_CONFIG && globalThis.EVINFRA_BASEMAP_CONFIG.stadiaApiKey) || "",
    keyParam: "api_key",
    tileSize: 256, // Stadia answers a refused request with a 512 x 512 "Invalid Authentication" PNG: any other size = refused
    short: "Plain", hint: "Quiet background for the planning layers (default)",
  },
};
// More detailed Stadia styles (same key, credits and tile size): OSM Bright draws shops, fuel, food, hotels and other amenities
// with icons and labels at street zoom; Outdoors adds terrain and parks. Same OpenStreetMap data, different drawing.
PROVIDERS.stadia_bright = { ...PROVIDERS.stadia_smooth, label: "Stadia Maps · OSM Bright", url: "https://tiles.stadiamaps.com/tiles/osm_bright/{z}/{x}/{y}.png", short: "Detailed", hint: "Shops, fuel, food, hotels and other places at street zoom" };
PROVIDERS.stadia_outdoors = { ...PROVIDERS.stadia_smooth, label: "Stadia Maps · Outdoors", url: "https://tiles.stadiamaps.com/tiles/outdoors/{z}/{x}/{y}.png", short: "Terrain", hint: "Terrain, parks and places" };

const PREF = "voltplan.basemap.v1", STYLE_PREF = "voltplan.basemap.style.v1";

export function createBasemap(container, { provider = "stadia_smooth", onChange } = {}) {
  let style = (() => { try { const s = localStorage.getItem(STYLE_PREF); return s && PROVIDERS[s] ? s : provider; } catch { return provider; } })();
  let P = PROVIDERS[style]; const key = P.key();
  const canvas = document.createElement("canvas");
  canvas.className = "sw-basemap"; canvas.setAttribute("aria-hidden", "true");
  container.append(canvas); // after the analytical canvas in the DOM (code taking "the first canvas" keeps working); stacked below by z-index
  const ctx = canvas.getContext("2d");
  const credit = document.createElement("div");
  credit.className = "sw-basemap-credit";
  credit.append("© ", ...P.credit.flatMap(([t, h], i) => [i ? " © " : "", Object.assign(document.createElement("a"), { href: h, target: "_blank", rel: "noopener", textContent: t })]));
  container.append(credit);

  let on = (() => { try { return localStorage.getItem(PREF) !== "off"; } catch { return true; } })();
  const st = { requested: 0, loaded: 0, failed: 0, refused: 0, z: null, skipped: "" };
  // A page from disk sends no Origin, so a keyless request is always refused: skip and use the built-in base.
  if (!key && !/^https?:/.test(globalThis.location ? location.protocol : "")) st.skipped = "file_without_key";
  const cache = new Map(); // "z/x/y" -> { img, ok: null | true | false }
  let last = null, raf = 0;

  const unavailable = () => !!st.skipped || (st.loaded === 0 && st.failed + st.refused >= 4);
  const active = () => on && !unavailable();
  const src = (z, x, y) => P.url.replace("{z}", z).replace("{x}", x).replace("{y}", y) + (key ? `?${P.keyParam}=${encodeURIComponent(key)}` : "");
  const lonOf = (x, z) => (x / 2 ** z) * 360 - 180;
  const latOf = (y, z) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / 2 ** z))) * 180) / Math.PI;
  const tileX = (lon, z) => Math.floor(((lon + 180) / 360) * 2 ** z);
  const tileY = (lat, z) => { const r = (lat * Math.PI) / 180; return Math.floor(((1 - Math.log(Math.tan(r) + 1 / Math.cos(r)) / Math.PI) / 2) * 2 ** z); };

  function request(z, x, y) {
    const k = `${z}/${x}/${y}`; let t = cache.get(k); if (t) return t;
    t = { img: new Image(), ok: null }; cache.set(k, t); st.requested++;
    t.img.decoding = "async";
    t.img.onload = () => { if (t.img.naturalWidth !== P.tileSize) { t.ok = false; st.refused++; } else { t.ok = true; st.loaded++; } changed(); };
    t.img.onerror = () => { t.ok = false; st.failed++; changed(); };
    t.img.src = src(z, x, y);
    if (cache.size > 600) for (const [k2, v] of cache) { if (v.ok !== null) { cache.delete(k2); if (cache.size <= 450) break; } } // shortcut: FIFO eviction, enough for one session
    return t;
  }
  let wasActive = active();
  function changed() { // a tile arrived: redraw the tiles only; tell the caller when availability flips
    if (active() !== wasActive) { wasActive = active(); credit.hidden = !wasActive; onChange && onChange(); }
    if (!raf) raf = requestAnimationFrame(() => { raf = 0; if (last) paint(last); });
  }

  // view: { W, H, dpr, s (px per km), corner(lat, lon) -> [sx, sy], bounds: [latMin, lonMin, latMax, lonMax] }
  function paint(v) {
    last = v;
    const { W, H, dpr } = v;
    if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) { canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr); }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H);
    credit.hidden = !active();
    if (!active()) return;
    // zoom: tile pixels per degree of longitude (256·2^z/360) closest to screen pixels per degree
    const z = Math.max(0, Math.min(P.maxZoom, Math.round(Math.log2((v.pxPerDegLon * dpr * 360) / P.tileSize))));
    st.z = z;
    const [la0, lo0, la1, lo1] = v.bounds;
    const x0 = Math.max(0, tileX(lo0, z)), x1 = Math.min(2 ** z - 1, tileX(lo1, z)), y0 = Math.max(0, tileY(la1, z)), y1 = Math.min(2 ** z - 1, tileY(la0, z));
    if ((x1 - x0 + 1) * (y1 - y0 + 1) > 400) return; // guard: never flood the provider
    ctx.imageSmoothingEnabled = true;
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) {
      const [ax, ay] = v.corner(latOf(y, z), lonOf(x, z)), [bx, by] = v.corner(latOf(y + 1, z), lonOf(x + 1, z));
      const w = bx - ax + 0.5, h = by - ay + 0.5, t = request(z, x, y);
      if (t.ok) { ctx.drawImage(t.img, ax, ay, w, h); continue; }
      for (let k = 1; k <= 5 && z - k >= 0; k++) { // until it arrives: the nearest loaded ancestor, cropped and scaled
        const pt = cache.get(`${z - k}/${x >> k}/${y >> k}`); if (!pt || !pt.ok) continue;
        const n = 2 ** k, sz = P.tileSize / n; ctx.drawImage(pt.img, (x % n) * sz, (y % n) * sz, sz, sz, ax, ay, w, h); break;
      }
    }
  }

  return {
    paint,
    active,
    isOn: () => on,
    setOn(v) { on = !!v; try { localStorage.setItem(PREF, on ? "on" : "off"); } catch { /* private mode */ } wasActive = active(); onChange && onChange(); },
    status: () => ({ provider: style, on, active: active(), keyed: !!key, ...st }), // never exposes the key
    styles: () => Object.entries(PROVIDERS).map(([id, p]) => ({ id, label: p.short || p.label, hint: p.hint || "", selected: id === style })),
    style: () => style,
    setStyle(id) { // switch the tile style: fresh tile cache (tiles of different styles must not mix), counters kept per style
      if (!PROVIDERS[id] || id === style) return;
      style = id; P = PROVIDERS[id]; cache.clear(); st.requested = st.loaded = st.failed = st.refused = 0;
      try { localStorage.setItem(STYLE_PREF, id); } catch { /* private mode */ }
      wasActive = active(); onChange && onChange();
    },
  };
}
