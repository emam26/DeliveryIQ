// Pure calculations and integrity checks for the documented public snapshot.
export const percent = (numerator, denominator) => denominator > 0 ? numerator / denominator * 100 : null;
export const days = hours => hours / 24;
const sum = values => values.reduce((total, value) => total + value, 0);
const integer = value => Number.isSafeInteger(value) && value >= 0;
function require(condition, message) {
  if (!condition) throw new Error(message);
}
export function validateSnapshot(d) {
  require(d.schemaVersion === 1 && d.snapshot.id === 1, "Unsupported evidence snapshot");
  const o = d.orders;
  require(Object.values(o).every(integer), "Invalid order counts");
  require(o.all >= o.delivered && o.delivered >= o.eligible && o.all >= o.durationEligible, "Order cohort mismatch");
  require(o.onTime + o.late === o.eligible && o.eligible > 0, "Delivery outcome mismatch");
  const p = d.promise;
  require([p.before, p.onDate, p.after].every(integer), "Invalid estimated-date counts");
  require(p.before + p.onDate === o.onTime && p.after === o.late, "Promise outcome mismatch");
  require(p.bands.length > 0 && p.bands.every(b => integer(b.eligible) && integer(b.late) && b.eligible >= b.late), "Invalid promise band");
  require(sum(p.bands.map(b => b.eligible)) === o.eligible && sum(p.bands.map(b => b.late)) === o.late, "Promise band reconciliation failed");
  const groups = d.reviews;
  require(groups.length === 2 && groups[0].group === "On time" && groups[1].group === "Late", "Invalid review groups");
  require(groups.every(g => [g.eligible,g.usable,g.oneStar,g.fiveStar].every(integer) && g.usable <= g.eligible && g.oneStar + g.fiveStar <= g.usable), "Review count mismatch");
  require(groups[0].eligible === o.onTime && groups[1].eligible === o.late, "Review cohort mismatch");
  require(new Set(d.regions.map(r => r.code)).size === d.regions.length && d.regions.every(r => integer(r.late) && r.lateRate >= 0 && r.lateRate <= 100 && Number.isFinite(r.meanDaysLate)), "Invalid regional examples");
  require(sum(d.regions.map(r => r.late)) <= o.late, "Regional count mismatch");
  require(d.regions.some(r => r.code === "SP") && d.regions.some(r => r.code === "RJ"), "Missing concentration evidence");
  const s = d.seller;
  require(Object.values(s).every(integer) && s.minimumEligible > 0 && s.withLate <= s.qualified && s.top10LateAttributions <= s.lateAttributions, "Seller aggregate mismatch");
  require(d.sourceRows.length === 6 && d.sourceRows.every(r => integer(r.rows)) && d.sourceRows.find(r => r.name === "Orders")?.rows === o.all, "Source inventory mismatch");
  require(d.quality.failedChecks === 0 && d.quality.reconciliationTotal > 0 && d.quality.reconciliationPassed === d.quality.reconciliationTotal, "Unvalidated metrics");
  require(d.snapshot.validationStatus === "Warning" && d.quality.warnings.length > 0, "Snapshot warning context missing");
  for (const values of [d.durationHours,d.daysLate]) require(Object.values(values).every(v => Number.isFinite(v) && v >= 0), "Invalid duration metrics");
  require(d.durationHours.median <= d.durationHours.p90 && d.durationHours.p90 <= d.durationHours.p95 && d.daysLate.median <= d.daysLate.p90, "Duration percentile mismatch");
  require(/^[a-f0-9]{40}$/.test(d.snapshot.sourceCommit) && /^[a-f0-9]{64}$/.test(d.snapshot.manifestSha256), "Invalid provenance");
  return d;
}
export function reviewBreakdown(group) {
  return [
    {label:"1 star",value:group.oneStar,color:"red"},
    {label:"2–4 stars",value:group.usable-group.oneStar-group.fiveStar,color:"gray"},
    {label:"5 stars",value:group.fiveStar,color:"green"},
  ];
}
export function concentration(d) {
  const selected = d.regions.filter(r => r.code === "SP" || r.code === "RJ");
  const combined = sum(selected.map(r => r.late));
  return {combined,other:d.orders.late-combined,share:percent(combined,d.orders.late)};
}
export function promiseBands(d, order) {
  const rows = d.promise.bands.map(b => ({...b,rate:percent(b.late,b.eligible)}));
  if (order === "rate") rows.sort((a,b)=>(b.rate ?? -1)-(a.rate ?? -1));
  if (order === "volume") rows.sort((a,b)=>b.eligible-a.eligible);
  return rows;
}


// The two short-promise bands are predefined in the documented analysis.
export function shortPromiseComparison(d) {
  const bands = d.promise.bands;
  const short = bands.filter(b => b.label === "Under 3 days" || b.label === "3 to <7 days");
  const other = bands.filter(b => !short.includes(b));
  require(short.length === 2 && other.length > 0, "Missing promise comparison cohorts");
  const summarize = rows => {
    const eligible = sum(rows.map(r => r.eligible));
    const late = sum(rows.map(r => r.late));
    return {eligible,late,rate:percent(late,eligible)};
  };
  const a = summarize(short), b = summarize(other);
  return {short:a,other:b,rateDifference:a.rate !== null && b.rate !== null ? a.rate-b.rate : null};
}

export function regionalRisk(d) {
  const rows = d.regions.map(r => ({
    code:r.code, state:r.state, late:r.late, rate:r.lateRate,
    meanDaysLate:r.meanDaysLate, lateShare:percent(r.late,d.orders.late)
  }));
  return {rows,benchmark:percent(d.orders.late,d.orders.eligible)};
}

export function reviewHeatmap(d) {
  const rows = d.reviews.map(g => ({
    group:g.group, usable:g.usable,
    cells:reviewBreakdown(g).map(r => ({
      label:r.label,count:r.value,share:percent(r.value,g.usable)
    }))
  }));
  const [onTime,late] = rows.map(r=>r.cells[0].share);
  return {
    rows,
    oneStarGap:onTime !== null && late !== null ? late-onTime : null,
    oneStarRatio:onTime > 0 && late !== null ? late/onTime : null
  };
}


// Minimum additional successes to reach a target, fixed denominator.
export function deliveryTarget(orders,target) {
  const {eligible,onTime,late}=orders;
  if (![eligible,onTime,late].every(Number.isSafeInteger) ||
      eligible<=0 || onTime<0 || late<0 || onTime+late!==eligible ||
      !Number.isFinite(target) || target<0 || target>100)
    throw new RangeError("Invalid target or baseline cohort");
  const required=Math.ceil(eligible*target/100-1e-10);
  const additional=Math.max(0,required-onTime);
  return {target,additional,remainingLate:late-additional,
    recoveryPercent:late===0?null:100*additional/late};
}
