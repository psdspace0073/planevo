// Icon set (design system p.07, Iconography): 24 px grid, 1.5 px stroke, round caps and joins, no fills. Icons inherit the text colour.
// Shapes follow the Lucide icon set (ISC licence, https://lucide.dev; see NOTICE.md); e-2W, e-3W and rupee are drawn in the same style.
const C = (cx, cy, r) => `<circle cx="${cx}" cy="${cy}" r="${r}"/>`;
const R = (x, y, w, h, rx = 1) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}"/>`;
const P = (...d) => d.map((x) => `<path d="${x}"/>`).join("");
export const ICONS = {
  overview: R(3, 3, 7, 9) + R(14, 3, 7, 5) + R(14, 12, 7, 9) + R(3, 16, 7, 5),
  map: P("M14.1 5.55a2 2 0 0 0 1.8 0l3.65-1.83A1 1 0 0 1 21 4.62v12.76a1 1 0 0 1-.55.9l-4.55 2.27a2 2 0 0 1-1.8 0l-4.2-2.1a2 2 0 0 0-1.8 0l-3.65 1.83A1 1 0 0 1 3 19.38V6.62a1 1 0 0 1 .55-.9L8.1 3.45a2 2 0 0 1 1.8 0z", "M15 5.76v15", "M9 3.24v15"),
  planBuilder: P("M3 7h11", "M18 7h3", "M3 17h3", "M10 17h11") + C(16, 7, 2) + C(8, 17, 2),
  plans: P("M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"),
  evidence: P("M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z", "m9 12 2 2 4-4"),
  copilot: P("M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z", "M8 8h8", "M8 12h5"),
  layers: P("M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z", "M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12", "M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17"),
  filter: P("M3 6h18", "M7 12h10", "M10 18h4"),
  search: C(11, 11, 7) + P("m21 21-4.3-4.3"),
  crosshair: C(12, 12, 6) + P("M12 2v4", "M12 18v4", "M2 12h4", "M18 12h4"),
  charger: P("M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"),
  connector: P("M14 13h2a2 2 0 0 1 2 2v2a2 2 0 0 0 4 0v-7a2 2 0 0 0-.59-1.42L18 5", "M14 21V5a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v16", "M2 21h13", "m9 8-2 3h3l-2 3"),
  e2w: C(5, 17, 3) + C(19, 17, 3) + P("M8 17h7l2-9h3", "M6 12h6"),
  e3w: C(7, 17, 2) + C(18, 17, 2) + P("M5 17H3V9a3 3 0 0 1 3-3h6l5 6h2a2 2 0 0 1 2 2v3h-1", "M9 17h7", "M12 6v6H3"),
  e4w: P("m21 8-2 2-1.5-3.7A2 2 0 0 0 15.65 5H8.4a2 2 0 0 0-1.9 1.26L5 10 3 8", "M7 14h.01", "M17 14h.01", "M5 18v2", "M19 18v2") + R(3, 10, 18, 8, 2),
  bus: P("M4 6 2 7", "M10 6h4", "m22 7-2-1", "M4 11h16", "M8 15h.01", "M16 15h.01", "M6 19v2", "M18 21v-2") + R(4, 3, 16, 16, 2),
  goods: P("M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2", "M15 18H9", "M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.62l-3.48-4.35A1 1 0 0 0 17.52 8H14") + C(17, 18, 2) + C(7, 18, 2),
  grid: P("M12 2v20", "M2 5h20", "M3 3v2", "M7 3v2", "M17 3v2", "M21 3v2", "m19 5-7 7-7-7"),
  site: P("M20 10c0 5-5.54 10.19-7.4 11.8a1 1 0 0 1-1.2 0C9.54 20.19 4 15 4 10a8 8 0 0 1 16 0") + C(12, 10, 3),
  decision: P("M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.33 2q2 0 3.07-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.53"),
  compare: P("M12 3v18") + R(4, 6, 5, 12) + R(15, 9, 5, 6),
  calendar: P("M8 2v4", "M16 2v4", "M3 10h18") + R(3, 4, 18, 18, 2),
  leadTime: C(12, 12, 10) + P("M12 6v6l4 2"),
  alerts: P("M10.27 21a2 2 0 0 0 3.46 0", "M3.26 15.33A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.67C19.41 13.96 18 12.5 18 8A6 6 0 0 0 6 8c0 4.5-1.41 5.96-2.74 7.33"),
  download: P("M12 3v12", "m7 10 5 5 5-5", "M5 21h14"),
  rupee: P("M6 3h12", "M6 8h12", "m6 13 8.5 8", "M6 13h3a5 5 0 0 0 0-10"),
  eye: P("M2.06 12.35a1 1 0 0 1 0-.7 10.75 10.75 0 0 1 19.88 0 1 1 0 0 1 0 .7 10.75 10.75 0 0 1-19.88 0") + C(12, 12, 3),
};
/** Markup for one icon (aria-hidden: the label next to it carries the meaning). Sizes 16, 20 or 24 only. */
export const iconSVG = (name, size = 16) => (ICONS[name] ? `<svg class="ds-icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONS[name]}</svg>` : "");
/** The same icon as a DOM node, or null for an unknown name. */
export function icon(name, size = 16) {
  if (!ICONS[name]) return null;
  const t = document.createElement("template"); t.innerHTML = iconSVG(name, size); return t.content.firstChild;
}
