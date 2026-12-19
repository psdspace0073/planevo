// Optional basemap configuration for outputs/maps/karnataka_bee_inventory_map.html.
// Copy to outputs/maps/basemap_config.js (gitignored) only if you need a Stadia Maps API key,
// e.g. when opening the HTML file directly (file://). Serving from localhost/127.0.0.1 needs no key.
// scripts/build_site.py builds this key into dist/ so the shared site shows Stadia tiles for anyone, anywhere;
// whoever receives dist/ can read the key, so use a key from a free-tier Stadia account with usage alerts.
window.EVINFRA_BASEMAP_CONFIG = {
  stadiaApiKey: "",
};
