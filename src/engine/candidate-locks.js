// Modify Candidate Sites (Portion 8, parameter 65): lock or exclude candidates on the map, as Infrastructure Edit Mode does for
// supply. Pure functions, no DOM. Changes live in the scenario's plan.locks only; the candidate registry is never changed.
export const EMPTY_LOCKS = () => ({ locked: [], excluded: [] });
export const lockCount = (l) => l.locked.length + l.excluded.length;

/** What can be done to a candidate (or a listed site offered as an upgrade), and why. Every change needs a reason. */
export function lockActions(item, pending) {
  const locked = pending.locked.includes(item.id), excluded = pending.excluded.includes(item.id);
  return [
    { id: "lock", on: locked, label: locked ? "Undo lock" : "Lock: reserve for funding",
      why: "Planned first and paid from the budget before the optimiser runs. If it is ineligible, outside the plan or unaffordable, it is reported, not silently dropped." },
    { id: "exclude", on: excluded, label: excluded ? "Undo exclusion" : "Exclude: never select",
      why: "The planner will not select it in this scenario. The source record is kept." },
  ];
}

/** Apply one action. Lock and exclude are exclusive: the latest choice wins. */
export function applyLock(pending, action, id) {
  const l = { locked: pending.locked.filter((x) => x !== id), excluded: pending.excluded.filter((x) => x !== id) };
  const was = action === "lock" ? pending.locked.includes(id) : pending.excluded.includes(id);
  if (!was) l[action === "lock" ? "locked" : "excluded"].push(id);
  return l;
}

/** The change list, with the outcome of each lock in the last saved run (planned, or the planner's warning). */
export function lockRows(l, M, out) {
  const item = (id) => M.items[M.itemIndex.get(id)], unit = (u) => (u >= 0 ? M.units[u].name : "outside units");
  const planned = out ? out.planner.chosenIds : new Set(), warn = (id) => (out ? out.planner.warnings.find((w) => w.startsWith(`${id} `)) : null);
  const row = (kind, id) => { const c = item(id); return { kind, id, label: c ? c.name || c.kind.replace(/_/g, " ") : id, where: c ? unit(c.unit) : "",
    what: kind === "locked" ? "Locked: reserved for funding" : "Excluded: never selected",
    outcome: kind === "locked" ? (planned.has(id) ? "planned" : warn(id) || "not yet run") : null }; };
  return [...l.locked.map((id) => row("locked", id)), ...l.excluded.map((id) => row("excluded", id))];
}

/** Public cost of the pending locks, by the planner's per-site cost of each one's category in the current run. */
export function lockedCost(l, M, out) {
  let t = 0;
  for (const id of l.locked) { const i = M.itemIndex.get(id); if (i === undefined) continue; const cat = out.planner.categories[i]; const per = out.costs && out.costs.per;
    if (per) t += (M.items[i].upgrade ? per.U : per[cat]).public; }
  return t;
}
