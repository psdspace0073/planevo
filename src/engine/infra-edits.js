// Infrastructure Edit Mode rules (Portion 5, parameter 6). Pure functions, no DOM.
// An edit is a scenario hypothesis on top of the listed infrastructure; the source registry is never changed.
export const EMPTY_EDITS = () => ({ removed: [], upgraded: [], added: [] });
export const editCount = (e) => e.removed.length + e.upgraded.length + e.added.length + (e.points || []).length + (e.modified || []).length;
// What can be added at a map point or coordinate, and what a listed site can be changed into (engine-core.js supply node, typed())
export const INFRA_TYPES = [["site", "Planner site configuration (car DC + light-EV guns)"], ["dc_car", "Car DC fast charger (1 gun)"], ["ac_car", "Car AC charger (1 gun)"], ["lev", "Light-EV charger (1 gun)"]];
export const MODIFY_TYPES = [...INFRA_TYPES, ["dc_plus", "Keep existing, add one car DC charger"]];
export const typeLabel = (t) => (MODIFY_TYPES.find(([k]) => k === t) || [t, t])[1];
const CLASS_LABEL = { lev: "light-EV", ac_car: "car AC", dc_car: "car DC", car_untyped: "car (type not stated)", legacy_dc: "legacy DC", unknown: "type not stated" };
/** A listed site's chargers in words, e.g. "car DC ×2, light-EV ×1" (a class without a count shows no number). */
export const currentType = (s) => [...s.present].map((k) => `${CLASS_LABEL[k] || k}${s.ch[k] ? ` ×${s.ch[k]}` : ""}`).join(", ") || "no charger listed";

/** What can be done to a map object, and why not. target = { type: "site", site } or { type: "candidate", c }. */
export function editActions(target, pending, params) {
  if (target.type === "site") {
    const s = target.site, removed = pending.removed.includes(s.id), upgraded = pending.upgraded.includes(s.id);
    if (s.user) return [{ id: "none", ok: false, why: "Added in this scenario: remove it from the change list instead." }];
    return [
      { id: "remove", on: removed, ok: true, label: removed ? "Keep this site" : "Remove from supply", why: "Treats the listing as not existing in this scenario. The source record is kept." },
      { id: "upgrade", on: upgraded, ok: !removed && s.access !== "restricted", label: upgraded ? "Undo upgrade" : "Upgrade: one more car DC charger",
        why: removed ? "A removed site cannot be upgraded." : s.access === "restricted" ? "Restricted or customer-only listings cannot be upgraded for public use." : "Hypothetical: whether the site has spare sanctioned load, space and owner consent is not known." },
    ];
  }
  const c = target.c, added = pending.added.includes(c.id), override = !!(params["plan.accessOverrides"] || {})[c.id];
  const ok = c.accessStatus === "eligible" || override;
  return [{ id: "add", on: added, ok: ok || added, label: added ? "Undo commissioning" : "Commission a site here",
    why: ok ? "Adds the planner's site configuration here, as if built. Land, grid connection and access are not verified."
      : `Not eligible: public access is ${c.accessStatus === "excluded" ? "ruled out" : "not confirmed"}${c.accessReason ? ` (${c.accessReason})` : ""}. Record access and permission first.` }];
}

/** Apply one action to the pending edits. Conflicts resolve towards the latest choice: removing a site drops its upgrade. */
export function applyEdit(pending, action, id) {
  const e = { removed: [...pending.removed], upgraded: [...pending.upgraded], added: [...pending.added] }, flip = (k) => { e[k] = e[k].includes(id) ? e[k].filter((x) => x !== id) : [...e[k], id]; };
  if (action === "remove") { flip("removed"); if (e.removed.includes(id)) e.upgraded = e.upgraded.filter((x) => x !== id); }
  else if (action === "upgrade") { if (!e.removed.includes(id)) flip("upgraded"); }
  else if (action === "add") flip("added");
  return e;
}

/** The change list: one row per edit, with a place name and what it does. */
export function editRows(e, M) {
  const site = (id) => M.sites[M.siteIndex.get(id)], cand = (id) => M.cands[M.candIndex.get(id)], unit = (u) => (u >= 0 ? M.units[u].name : "outside units");
  return [...e.removed.map((id) => ({ kind: "removed", id, label: `Listed site ${id}`, where: site(id) ? unit(site(id).unit) : "", what: "Removed from supply" })),
    ...e.upgraded.map((id) => ({ kind: "upgraded", id, label: `Listed site ${id}`, where: site(id) ? unit(site(id).unit) : "", what: "One more car DC charger" })),
    ...e.added.map((id) => { const c = cand(id); return { kind: "added", id, label: c ? c.name || c.kind.replace(/_/g, " ") : id, where: c ? unit(c.unit) : "", what: "Commissioned (planner site configuration)" }; }),
    ...(e.points || []).map((p) => ({ kind: "added", id: p.id, label: typeLabel(p.type), where: `${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}`, what: "Added (scenario only)" })),
    ...(e.modified || []).map((m) => ({ kind: "modified", id: m.id, label: `Listed site ${m.id}`, where: site(m.id) ? unit(site(m.id).unit) : "", what: `Changed to: ${typeLabel(m.type)}` }))];
}
