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


// A reviewed commercial extension is optional; null is not a measured zero.
const finite = v => typeof v === "number" && Number.isFinite(v) && v >= 0;
const money = v => finite(v) && Math.abs(v*100-Math.round(v*100)) < 0.001;
const cents = v => Math.round(v*100);
const validMonth = v => typeof v==="string" && /^\d{4}-(0[1-9]|1[0-2])$/.test(v);
const keyset = (obj, keys) => obj && typeof obj === "object" && !Array.isArray(obj) &&
  Object.keys(obj).length===keys.length && keys.every(k=>Object.hasOwn(obj,k));
const keysUnique = (rows, fn) => new Set(rows.map(fn)).size===rows.length;
const sameMoney = (rows, field, target) => sum(rows.map(r=>cents(r[field]??0)))===cents(target);
const requireRows = (rows, fn, name) => require(Array.isArray(rows)&&rows.every(fn),"Invalid "+name);
export function validateBI(d) {
  const b=d.bi;
  if(b==null)return null;
  require(keyset(b,["schemaVersion","provenance","overview","exclusions","monthly","categories","regions","cohorts","segments","stages","stageExclusions","forecast"])&&b.schemaVersion===1,"Unsupported BI extension");
  const p=b.provenance, o=b.overview;
  require(keyset(p,["snapshotId","manifestSha256","validationRun","validationStatus","biChecks","reconciliation","rawOrdersReconciled"]) &&
    p.snapshotId===d.snapshot.id && p.manifestSha256===d.snapshot.manifestSha256 &&
    integer(p.validationRun)&&p.validationRun>0&&["Passed","Warning"].includes(p.validationStatus)&&p.biChecks===7 && p.reconciliation==="passed" && p.rawOrdersReconciled===d.orders.all,"BI provenance mismatch");
  require(keyset(o,["orders","excluded","merchandise","freight","customers","repeat","asOf","missingCustomerOrders","missingPurchaseMonth"])&&
    [o.orders,o.excluded,o.customers,o.repeat,o.missingCustomerOrders,o.missingPurchaseMonth].every(integer)&&
    money(o.merchandise)&&money(o.freight)&&o.orders+o.excluded===d.orders.all&&
    o.orders<=d.orders.delivered&&o.repeat<=o.customers&&o.customers<=o.orders-o.missingCustomerOrders&&
    (o.asOf===null||/^\d{4}-\d{2}-\d{2}$/.test(o.asOf)), "Invalid BI overview");
  require(b.exclusions && Object.keys(b.exclusions).every(k=>["not_delivered","invalid_purchase_date","missing_items","invalid_or_duplicate_items"].includes(k))&&
    Object.values(b.exclusions).every(integer)&&sum(Object.values(b.exclusions))===o.excluded,"Commercial exclusion mismatch");
  requireRows(b.monthly,r=>keyset(r,["month","orders","all_orders","merchandise","freight"])&&validMonth(r.month)&&
    integer(r.orders)&&integer(r.all_orders)&&r.orders<=r.all_orders&&
    (r.orders?money(r.merchandise)&&money(r.freight):r.merchandise===null&&r.freight===null),"monthly rows");
  require(keysUnique(b.monthly,r=>r.month)&&sum(b.monthly.map(r=>r.all_orders))+o.missingPurchaseMonth===d.orders.all&&
    sum(b.monthly.map(r=>r.orders))===o.orders&&sameMoney(b.monthly,"merchandise",o.merchandise)&&sameMoney(b.monthly,"freight",o.freight),"Monthly BI reconciliation failed");
  const periods=new Set(b.monthly.map(r=>r.month));
  requireRows(b.categories,r=>keyset(r,["month","category","merchandise","freight","items"])&&periods.has(r.month)&&
    typeof r.category==="string"&&r.category.length>0&&r.category.length<200&&money(r.merchandise)&&money(r.freight)&&integer(r.items)&&r.items>0,"category rows");
  require(keysUnique(b.categories,r=>JSON.stringify([r.month,r.category]))&&sameMoney(b.categories,"merchandise",o.merchandise)&&sameMoney(b.categories,"freight",o.freight),"Category BI reconciliation failed");
  requireRows(b.regions,r=>keyset(r,["month","state","orders","merchandise","freight","eligible","late"])&&periods.has(r.month)&&
    typeof r.state==="string"&&(/^([A-Z]{2})$/.test(r.state)||r.state==="(Missing state)")&&
    [r.orders,r.eligible,r.late].every(integer)&&r.late<=r.eligible&&r.eligible<=r.orders&&money(r.merchandise)&&money(r.freight),"regional rows");
  require(keysUnique(b.regions,r=>JSON.stringify([r.month,r.state]))&&sum(b.regions.map(r=>r.orders))===o.orders&&
    sameMoney(b.regions,"merchandise",o.merchandise)&&sameMoney(b.regions,"freight",o.freight),"Regional BI reconciliation failed");
  requireRows(b.cohorts,r=>keyset(r,["month","offset","size","active"])&&validMonth(r.month)&&
    [r.offset,r.size].every(integer)&&r.size>=30&&
    (r.offset===0?r.active===r.size:r.active===null||
      (integer(r.active)&&r.active<=r.size&&
        (r.active===0||r.active>=30)&&(r.size-r.active===0||r.size-r.active>=30))),"cohort rows");
  require(keysUnique(b.cohorts,r=>r.month+":"+r.offset),"Duplicate cohort cells");
  const cohortSizes=new Map(b.cohorts.filter(r=>r.offset===0).map(r=>[r.month,r.size]));
  require(b.cohorts.every(r=>cohortSizes.get(r.month)===r.size),"Cohort size/anchor mismatch");
  requireRows(b.segments,r=>keyset(r,["segment","band","customers","orders","merchandise"])&&
    ["Active repeat","Lapsed repeat","Recent single purchase","Older single purchase"].includes(r.segment)&&
    ["Higher value","Lower value"].includes(r.band)&&integer(r.customers)&&integer(r.orders)&&r.orders>=r.customers&&money(r.merchandise),"RFM rows");
  require(keysUnique(b.segments,r=>r.segment+":"+r.band)&&sum(b.segments.map(r=>r.customers))===o.customers&&
    sum(b.segments.map(r=>r.orders))===o.orders-o.missingCustomerOrders&&
    sum(b.segments.filter(r=>r.segment.endsWith("repeat")).map(r=>r.customers))===o.repeat,"RFM reconciliation failed");
  requireRows(b.stages,r=>keyset(r,["month","class","all","eligible","approval_hours","dispatch_hours","transit_hours"])&&
    (r.month===""||periods.has(r.month))&&["On time","Late","Unclassified"].includes(r.class)&&integer(r.all)&&integer(r.eligible)&&
    r.eligible<=r.all&&[r.approval_hours,r.dispatch_hours,r.transit_hours].every(finite)&&
    (r.eligible>0||r.approval_hours+r.dispatch_hours+r.transit_hours===0),"stage rows");
  require(keysUnique(b.stages,r=>r.month+":"+r.class)&&sum(b.stages.map(r=>r.all))===d.orders.all&&
    b.stageExclusions&&Object.keys(b.stageExclusions).every(k=>["","not_delivered","missing_stage_timestamp","non_monotonic_stage_timestamp"].includes(k))&&Object.values(b.stageExclusions).every(integer)&&
    sum(Object.values(b.stageExclusions))===d.orders.all&&
    (b.stageExclusions[""]??0)===sum(b.stages.map(r=>r.eligible)),"Stage reconciliation failed");
  const f=b.forecast;
  require(f&&["evaluated","insufficient_history","non_contiguous_history"].includes(f.status),"Invalid forecast status");
  if(f.status==="evaluated"){
    require(keyset(f,["status","selected_model","validation","holdout","holdout_rows","next_month","next_orders","history"])&&
      ["naive","moving_average_3","seasonal_naive_12"].includes(f.selected_model)&&validMonth(f.next_month)&&finite(f.next_orders),"Invalid forecast");
    requireRows(f.history,r=>keyset(r,["month","orders"])&&validMonth(r.month)&&integer(r.orders),"forecast history");
    requireRows(f.holdout_rows,r=>keyset(r,["month","actual","predicted"])&&validMonth(r.month)&&integer(r.actual)&&finite(r.predicted),"forecast holdout");
    require(f.history.length>=15&&f.holdout_rows.length===3&&
      f.validation&&f.holdout&&Object.hasOwn(f.holdout,f.selected_model)&&
      Object.hasOwn(f.validation,f.selected_model)&&Object.keys(f.validation).length>=2&&
      keyset(f.holdout,Object.keys(f.validation)),"Forecast evidence missing");
    const interior=[...b.monthly].sort((a,b)=>a.month.localeCompare(b.month)).slice(1,-1);
    require(f.history.length===interior.length&&f.history.every((r,i)=>r.month===interior[i].month&&r.orders===interior[i].all_orders),"Forecast history does not match interior demand");
    require(f.holdout_rows.every((r,i)=>r.month===f.history.at(i-3).month&&r.actual===f.history.at(i-3).orders),"Forecast holdout demand mismatch");
    require(Object.values(f.validation).every(score=>score.mae>=f.validation[f.selected_model].mae),"Model selection mismatch");
    require(Object.values(f.holdout).every(score=>score.observations===3),"Holdout count mismatch");
    for(const group of [f.validation,f.holdout])for(const [model,score] of Object.entries(group)){
      require(["naive","moving_average_3","seasonal_naive_12"].includes(model)&&
        keyset(score,["mae","wape","observations"])&&finite(score.mae)&&(score.wape===null||finite(score.wape))&&integer(score.observations),"Invalid model score");
    }
  }else require(keyset(f,["status","observations"])&&integer(f.observations),"Invalid unavailable forecast");
  return b;
}

// Scope commercial filters to sales, categories and states. Never apply them to
// the separately published delivery or customer cohorts.
export function commercialSlice(b,start,end) {
  require(validMonth(start)&&validMonth(end)&&start<=end,"Invalid month range");
  const inRange=r=>r.month>=start&&r.month<=end;
  const monthly=b.monthly.filter(inRange).sort((a,b)=>a.month.localeCompare(b.month));
  const orders=sum(monthly.map(r=>r.orders));
  const merchandise=sum(monthly.map(r=>cents(r.merchandise??0)))/100;
  const freight=sum(monthly.map(r=>cents(r.freight??0)))/100;
  const grouped=new Map();
  for(const r of b.categories.filter(inRange)){
    const g=grouped.get(r.category)||{category:r.category,merchandise:0,freight:0,items:0};
    g.merchandise+=cents(r.merchandise);g.freight+=cents(r.freight);g.items+=r.items;
    grouped.set(r.category,g);
  }
  const ranked=[...grouped.values()].sort((a,b)=>b.merchandise-a.merchandise||a.category.localeCompare(b.category));
  const categories=ranked.map(g=>{
    const cumulative=sum(ranked.filter(r=>r.merchandise>=g.merchandise).map(r=>r.merchandise));
    return {...g,merchandise:g.merchandise/100,freight:g.freight/100,
      cumulativeShare:percent(cumulative,cents(merchandise))};
  });
  return {orders,merchandise,freight,aov:orders?merchandise/orders:null,
    freightShare:percent(freight,merchandise),monthly,categories};
}
