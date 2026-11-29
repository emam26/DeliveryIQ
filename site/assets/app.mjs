import { percent, days, validateSnapshot, reviewBreakdown, concentration, promiseBands } from "./metrics.mjs";

const nf = new Intl.NumberFormat("en-US");
const n = value => nf.format(value);
const fixed = (value, places=2) => Number(value).toFixed(places);
const pct = value => value === null ? "N/A" : fixed(value)+"%";
const get = id => document.getElementById(id);

function element(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = String(text);
  return node;
}
function set(id, ...nodes) { get(id).replaceChildren(...nodes); }
function kpi(label, value, detail, tone="") {
  const node=element("div","kpi "+tone);
  node.append(element("div","kpi-label",label),element("div","kpi-value",value),element("div","kpi-detail",detail));
  return node;
}
function bar(label,value,max,display,caption="",color="") {
  const row=element("div","bar-row");
  const head=element("div","bar-label");
  head.append(element("span",null,label),element("strong",null,display));
  const track=element("div","track");
  track.setAttribute("aria-hidden","true");
  const fill=element("span","fill "+color);
  fill.style.width=(max>0 ? Math.min(100,Math.max(0,value/max*100)) : 0)+"%";
  track.append(fill);
  row.append(head,track);
  if(caption)row.append(element("div","bar-caption",caption));
  return row;
}
function stack(items,total) {
  const box=element("div");
  const chart=element("div","stack");
  chart.setAttribute("aria-hidden","true");
  const legend=element("div","legend");
  for(const item of items) {
    const seg=element("span","segment "+item.color);
    seg.style.width=(percent(item.value,total) ?? 0)+"%";
    chart.append(seg);
    const row=element("div","legend-row");
    row.append(element("span","dot "+item.color),element("span",null,item.label+": "+n(item.value)+" ("+pct(percent(item.value,total))+")"));
    legend.append(row);
  }
  box.append(chart,legend);
  return box;
}
function insight(title,body) {
  const node=element("div","insight");
  node.append(element("strong",null,title),element("p",null,body));
  return node;
}
function table(headers,rows,total=null) {
  const t=element("table");
  const head=element("thead"),hr=element("tr");
  headers.forEach(h=>{const cell=element("th",null,h);cell.scope="col";hr.append(cell);});
  head.append(hr);t.append(head);
  const body=element("tbody");
  rows.forEach(row=>{const tr=element("tr");row.forEach((v,i)=>{const td=element(i===0?"th":"td",null,v);if(i===0)td.scope="row";tr.append(td);});body.append(tr);});
  t.append(body);
  if(total){const foot=element("tfoot"),tr=element("tr");total.forEach(v=>tr.append(element("td",null,v)));foot.append(tr);t.append(foot);}
  return t;
}
function render(d) {
  const o=d.orders, c=concentration(d);
  get("snapshot-label").textContent="Snapshot #"+d.snapshot.id+" · "+d.snapshot.exportDate;
  get("source-link").href="https://github.com/emam26/olist-delivery-performance-analysis/blob/"+d.snapshot.sourceCommit+"/docs/ANALYSIS_FINDINGS.md";
  set("kpis",
    kpi("Total source orders",n(o.all),"Canonical order population"),
    kpi("On-time rate",pct(percent(o.onTime,o.eligible)),n(o.onTime)+" of "+n(o.eligible)+" eligible","good"),
    kpi("Late orders",n(o.late),pct(percent(o.late,o.eligible))+" of eligible","warn"),
    kpi("Mean delivery duration",fixed(days(d.durationHours.mean))+" d",n(o.durationEligible)+" duration-eligible orders"),
    kpi("Median delivery duration",fixed(days(d.durationHours.median))+" d","50th percentile"),
    kpi("P90 delivery duration",fixed(days(d.durationHours.p90))+" d","90th percentile"));
  set("delivery-outcome",stack([{label:"On time",value:o.onTime,color:"green"},{label:"Late",value:o.late,color:"red"}],o.eligible),
    element("p","note",n(o.all-o.eligible)+" source orders are excluded from delivery-status metrics."));
  set("priorities",
    insight("Focus on delay severity","The median late order misses its estimate by "+n(d.daysLate.median)+" calendar days; P90 is "+n(d.daysLate.p90)+" days."),
    insight("Prioritize geographic investigation","São Paulo and Rio de Janeiro account for "+pct(c.share)+" of distinct late orders."),
    insight("Investigate customer dissatisfaction","One-star reviews: "+pct(percent(d.reviews[1].oneStar,d.reviews[1].usable))+" late versus "+pct(percent(d.reviews[0].oneStar,d.reviews[0].usable))+" on time."));
  const durationRows=[["Mean",d.durationHours.mean],["Median",d.durationHours.median],["P90",d.durationHours.p90],["P95",d.durationHours.p95]];
  set("duration-chart",...durationRows.map(([label,h])=>bar(label,days(h),days(d.durationHours.p95),fixed(days(h))+" d")));
  set("severity-chart",...Object.entries({Mean:d.daysLate.mean,Median:d.daysLate.median,P90:d.daysLate.p90}).map(([label,v])=>bar(label,v,d.daysLate.p90,fixed(v)+" d","","amber")));
  set("promise-outcomes",stack([{label:"Before estimate",value:d.promise.before,color:"green"},{label:"On date",value:d.promise.onDate,color:"gray"},{label:"After estimate",value:d.promise.after,color:"red"}],o.eligible),
    bar("Mean promised window",d.promise.meanDays,d.promise.meanDays,fixed(d.promise.meanDays)+" d"),
    bar("Mean actual duration",d.promise.meanActualDays,d.promise.meanDays,fixed(d.promise.meanActualDays)+" d","","green"));
  const showPromise=()=>{const rows=promiseBands(d,get("promise-sort").value);set("promise-chart",...rows.map(r=>bar(r.label,r.rate??0,100,pct(r.rate),n(r.late)+" late / "+n(r.eligible)+" eligible","amber")));};
  get("promise-sort").addEventListener("change",showPromise);showPromise();
  const showRegions=()=>{
    const key=get("region-metric").value;
    const value=r=>key==="late"?r.late:key==="rate"?r.lateRate:r.meanDaysLate;
    const max=key==="rate"?100:Math.max(...d.regions.map(value));
    const display=r=>key==="late"?n(r.late):key==="rate"?pct(r.lateRate):fixed(r.meanDaysLate)+" d";
    set("regions-chart",...[...d.regions].sort((a,b)=>value(b)-value(a)).map(r=>bar(r.state+" ("+r.code+")",value(r),max,display(r),n(r.late)+" late · "+pct(r.lateRate)+" late rate · "+fixed(r.meanDaysLate)+" mean days late","red")));
  };
  get("region-metric").addEventListener("change",showRegions);showRegions();
  const sp=d.regions.find(r=>r.code==="SP"),rj=d.regions.find(r=>r.code==="RJ");
  set("concentration",stack([{label:"São Paulo",value:sp.late,color:"blue"},{label:"Rio de Janeiro",value:rj.late,color:"amber"},{label:"All other states",value:c.other,color:"gray"}],o.late),
    element("div","kpi-value",pct(c.share)),
    element("p","muted",n(c.combined)+" of "+n(o.late)+" distinct late orders are in these two states."));
  set("seller-stats",kpi("Qualified sellers",n(d.seller.qualified),"Minimum "+d.seller.minimumEligible+" eligible attributed orders"),
    kpi("Sellers with late orders",n(d.seller.withLate),"Of qualified sellers"),
    kpi("Top 10 share",pct(percent(d.seller.top10LateAttributions,d.seller.lateAttributions)),n(d.seller.top10LateAttributions)+" / "+n(d.seller.lateAttributions)+" late attributions"));
  set("review-chart",...d.reviews.map(g=>{
    const group=element("div","review-group"),heading=element("div","review-head");
    heading.append(element("span",null,g.group),element("span",null,n(g.usable)+" usable reviews"));
    group.append(heading,stack(reviewBreakdown(g),g.usable));return group;
  }));
  set("review-coverage",...d.reviews.map(g=>bar(g.group,g.usable/g.eligible*100,100,pct(percent(g.usable,g.eligible)),n(g.eligible-g.usable)+" without usable review · "+n(g.eligible)+" eligible")));
  const totalRows=d.sourceRows.reduce((s,r)=>s+r.rows,0);
  set("source-rows",table(["Source","Rows"],d.sourceRows.map(r=>[r.name,n(r.rows)]),["Total staged records",n(totalRows)]),
    element("p","note","Historical purchase cohorts: "+d.snapshot.period+"."));
  const warnings=element("ul","quality-list");d.quality.warnings.forEach(w=>warnings.append(element("li",null,w)));
  set("quality-results",element("div","quality-status","Validation: "+d.snapshot.validationStatus),
    element("p",null,d.quality.reconciliationPassed+"/"+d.quality.reconciliationTotal+" independent Python-to-SQL checks passed; no failed validation checks."),
    table(["Excluded cohort","Orders"],[["Delivery status",n(o.all-o.eligible)],["Delivery duration",n(o.all-o.durationEligible)]]),
    warnings,element("p","note","Validation run #"+d.snapshot.validationRun+". Exclusions and warnings are retained, not converted to zero."));
}
async function start() {
  try {
    const response=await fetch(new URL("../data/snapshot.json",import.meta.url));
    if(!response.ok)throw new Error("Snapshot not available");
    const data=validateSnapshot(await response.json());
    render(data);
    get("dashboard").hidden=false;get("load-status").hidden=true;
  }catch(error) {
    console.error("Snapshot load failed:",error);
    get("load-status").textContent="The validated snapshot could not be loaded. Please refresh or use the source repository.";
    get("load-status").setAttribute("role","alert");
  }
}
start();
