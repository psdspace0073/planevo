# NOTICE: third-party material and design references

## Bundled fonts (SIL Open Font License 1.1)

| File | Font | Copyright | Obtained |
|---|---|---|---|
| `public/fonts/inter-latin-wght-normal.woff2` | Inter (variable, Latin subset) | The Inter Project Authors (https://github.com/rsms/inter) | Fontsource CDN, `https://cdn.jsdelivr.net/fontsource/fonts/inter:vf@latest/latin-wght-normal.woff2`, 14 Dec 2026 |
| `public/fonts/space-grotesk-latin-wght-normal.woff2` | Space Grotesk (variable, Latin subset) | The Space Grotesk Project Authors (https://github.com/floriankarsten/space-grotesk) | Fontsource CDN, `https://cdn.jsdelivr.net/fontsource/fonts/space-grotesk:vf@latest/latin-wght-normal.woff2`, 14 Dec 2026 |

Licence text: https://openfontlicense.org. The fonts may be bundled and redistributed with the site. They may not be sold on their own.

## Design references (EV Infra Master UI/UX Design System, pages 22-23 and 29-30)

No third-party code was copied. Each component was rebuilt in plain JavaScript and CSS against the design tokens. The references named in the design system shaped these components:

| Component (file) | Reference | Licence |
|---|---|---|
| Command bar, Ctrl+K (`src/modules/ds-shell.js`) | cmdk, https://cmdk.paco.me, https://github.com/pacocoursey/cmdk; shadcn/ui Command, https://v3.shadcn.com/docs/components/command | MIT (pattern only) |
| Explore pill (`.ds-pill`, `src/design-system.css`) | Ref 14, https://uiverse.io/nathAd17/heavy-warthog-57 | MIT (pattern only) |
| Tile-assembly loader (`.ds-tiles`) | Ref 19, https://uiverse.io/alexruix/neat-tiger-82 | MIT (pattern only) |
| Line illustration that draws once (`.ds-lineart`) | Ref 01, https://recent.design/i/d3jjask-endel-manifesto | Reference only |
| Scale-up tile cartogram (`.ds-tilemap`) | Ref 08, https://dribbble.com/shots/26979422-Global-threat-monitor | Reference only |
| Call to action on imagery (`.ds-cta`) | Ref 12, https://www.n49p.com | Reference only |
| Line icons (`src/icons.js`, design system p.07) | Lucide, https://lucide.dev (shapes redrawn; e-2W, e-3W and rupee drawn in the same style) | ISC |
| Landing page call to action (`#welcome`) | Ref 12, https://www.n49p.com | Reference only |
| FAQ accordion (`.ds-faq`) | Ref 13, https://curated.design/sections/2192/ | Reference only |
| Listed-to-usable waterfall, "View data" tables | FT Visual Vocabulary, https://ft.com/vocabulary; Dashboard Design Patterns, https://dashboarddesignpatterns.github.io/patterns.html | Reference only |
| Map "View as table", map legend and layer patterns | Map UI Patterns, https://mapuipatterns.com | Reference only |
| Motion timings and easing | https://emilkowal.ski/ui/great-animations | Reference only |

References from the design system that are not used yet, with the reason:

- **Tremor, deck.gl, kepler.gl, MapLibre GL JS, Esri Calcite:** the site is plain JavaScript with its own canvas map, and these libraries would add dependencies the project has not approved.
- **Componentry and ThreeUI:** neither names a clear licence, so the design system says to treat them as reference only until confirmed.
- **Animmaster:** paid.
- **Uiverse Refs 15-18, 20-22; recent.design morphing tooltip, route map card, empty state and border beam:** these back components that are not built yet.
