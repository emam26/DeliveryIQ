import { percent, days, validateSnapshot, concentration, promiseBands, shortPromiseComparison, regionalRisk, reviewHeatmap, deliveryTarget, validateBI, commercialSlice } from "./metrics.mjs?v=20261207.2";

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

function svgEl(tag,attrs={},text) {
  const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
  for(const [key,value] of Object.entries(attrs))node.setAttribute(key,String(value));
  if(text!==undefined)node.textContent=String(text);
  return node;
}
function renderScatter(d) {
  const {rows,benchmark}=regionalRisk(d);
  const W=760,H=330,L=76,R=28,T=28,B=62;
  const xMax=Math.max(500,Math.ceil(Math.max(...rows.map(r=>r.late))/500)*500);
  const yMax=Math.max(25,Math.ceil(Math.max(benchmark,...rows.map(r=>r.rate))/5)*5);
  const x=v=>L+v/xMax*(W-L-R), y=v=>H-B-v/yMax*(H-T-B);
  const svg=svgEl("svg",{viewBox:"0 0 "+W+" "+H,class:"risk-scatter",role:"img","aria-labelledby":"scatter-title scatter-desc"});
  svg.append(svgEl("title",{id:"scatter-title"},"Late order volume versus late delivery rate"),
    svgEl("desc",{id:"scatter-desc"},"Three state examples: "+rows.map(r=>r.state+" "+n(r.late)+" late orders, "+pct(r.rate)).join("; ")+". Overall late rate "+pct(benchmark)+"."));
  for(let i=0;i<=5;i++){
    const value=yMax*i/5,py=y(value);
    svg.append(svgEl("line",{x1:L,y1:py,x2:W-R,y2:py,class:"plot-grid"}),
      svgEl("text",{x:L-12,y:py+4,"text-anchor":"end",class:"plot-tick"},fixed(value,0)+"%"));
  }
  for(let i=0;i<=4;i++){
    const value=xMax*i/4,px=x(value);
    svg.append(svgEl("line",{x1:px,y1:T,x2:px,y2:H-B,class:"plot-grid"}),
      svgEl("text",{x:px,y:H-B+22,"text-anchor":"middle",class:"plot-tick"},n(value)));
  }
  svg.append(svgEl("line",{x1:L,y1:H-B,x2:W-R,y2:H-B,class:"plot-axis"}),
    svgEl("line",{x1:L,y1:T,x2:L,y2:H-B,class:"plot-axis"}),
    svgEl("line",{x1:L,y1:y(benchmark),x2:W-R,y2:y(benchmark),class:"plot-benchmark"}),
    svgEl("text",{x:L+8,y:y(benchmark)-8,class:"plot-benchmark-label"},"Overall "+pct(benchmark)),
    svgEl("text",{x:(L+W-R)/2,y:H-10,"text-anchor":"middle",class:"plot-label"},"Late orders (count)"),
    svgEl("text",{x:18,y:(T+H-B)/2,transform:"rotate(-90 18 "+(T+H-B)/2+")","text-anchor":"middle",class:"plot-label"},"Late rate"));
  for(const row of rows) {
    const px=x(row.late),py=y(row.rate);
    const group=svgEl("g",{"aria-hidden":"true"});
    const circle=svgEl("circle",{cx:px,cy:py,r:7,class:row.code==="RJ"?"plot-point priority-point":"plot-point"});
    circle.append(svgEl("title",{},row.state+": "+n(row.late)+" late · "+pct(row.rate)+" · "+fixed(row.meanDaysLate)+" mean days late"));
    const right=px<W-R-65;
    group.append(circle,svgEl("text",{x:px+(right?12:-12),y:py-10,"text-anchor":right?"start":"end",class:"plot-point-label"},row.code));
    svg.append(group);
  }
  const sp=rows.find(r=>r.code==="SP"),rj=rows.find(r=>r.code==="RJ");
  const wrapper=element("div","scatter-layout");
  const chart=element("div","scatter-frame");chart.append(svg);
  const details=element("div","scatter-details");
  details.append(table(["State","Late orders","Late rate","Mean days late"],rows.map(r=>[r.code,n(r.late),pct(r.rate),fixed(r.meanDaysLate)])));
  if(sp&&rj)details.append(insight("A balanced investigation priority","Rio de Janeiro has "+fixed(rj.rate/sp.rate,1)+"× São Paulo’s observed late rate and "+fixed(rj.meanDaysLate-sp.meanDaysLate,1)+" more mean days late. São Paulo has the larger late-order count."));
  wrapper.append(chart,details);
  set("regional-scatter",wrapper);
}
function heatClass(value) {
  if(value===null)return "heat-na";
  if(value>=50)return "heat-5";
  if(value>=35)return "heat-4";
  if(value>=20)return "heat-3";
  if(value>=10)return "heat-2";
  return "heat-1";
}
function renderReviewHeatmap(d) {
  const result=reviewHeatmap(d);
  const wrapper=element("div","heatmap-wrap");
  const t=element("table","review-heatmap");
  const caption=element("caption","sr-only","Review score proportions and counts by delivery outcome");
  t.append(caption);
  const thead=element("thead"),hr=element("tr");
  ["Delivery",...result.rows[0].cells.map(c=>c.label)].forEach(label=>{
    const th=element("th",null,label);th.scope="col";hr.append(th);
  });
  thead.append(hr);t.append(thead);
  const tbody=element("tbody");
  result.rows.forEach(row=>{
    const tr=element("tr"),th=element("th",null,row.group);
    th.scope="row";th.append(element("span","heat-denominator",n(row.usable)+" usable"));
    tr.append(th);
    row.cells.forEach(cell=>{
      const td=element("td",null);
      const box=element("div","heat-cell "+heatClass(cell.share));
      box.append(element("strong",null,pct(cell.share)),element("span",null,n(cell.count)));
      td.append(box);tr.append(td);
    });tbody.append(tr);
  });t.append(tbody);
  const legend=element("div","heat-legend");legend.append(element("span",null,"Lower share"));
  for(let i=1;i<=5;i++)legend.append(element("span","heat-key heat-"+i));
  legend.append(element("span",null,"Higher share"));
  legend.setAttribute("aria-hidden","true");
  wrapper.append(t,legend);
  if(result.oneStarGap!==null&&result.oneStarRatio!==null)
    wrapper.append(insight("Customer dissatisfaction signal","The late-delivery group has a "+fixed(result.oneStarGap,1)+" percentage-point higher one-star share ("+fixed(result.oneStarRatio,1)+"× the on-time share). This is an observed association, not a causal effect."));
  set("review-chart",wrapper);
}

function render(d) {
  const o=d.orders, c=concentration(d);
  get("source-link").href="https://github.com/emam26/DeliveryIQ/blob/"+d.snapshot.sourceCommit+"/docs/ANALYSIS_FINDINGS.md";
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
  const compare=shortPromiseComparison(d);
  if(compare.rateDifference!==null)set("promise-insight",
    insight("Short promise windows",pct(compare.short.rate)+" late among "+n(compare.short.eligible)+" orders promised under 7 days, versus "+pct(compare.other.rate)+" among "+n(compare.other.eligible)+" orders with longer promises. The difference is descriptive, not a policy effect."));
  const showRegions=()=>{
    const key=get("region-metric").value;
    const value=r=>key==="late"?r.late:key==="rate"?r.lateRate:r.meanDaysLate;
    const max=key==="rate"?100:Math.max(...d.regions.map(value));
    const display=r=>key==="late"?n(r.late):key==="rate"?pct(r.lateRate):fixed(r.meanDaysLate)+" d";
    set("regions-chart",...[...d.regions].sort((a,b)=>value(b)-value(a)).map(r=>bar(r.state+" ("+r.code+")",value(r),max,display(r),n(r.late)+" late · "+pct(r.lateRate)+" late rate · "+fixed(r.meanDaysLate)+" mean days late","red")));
  };
  get("region-metric").addEventListener("change",showRegions);showRegions();
  renderScatter(d);
  const sp=d.regions.find(r=>r.code==="SP"),rj=d.regions.find(r=>r.code==="RJ");
  set("concentration",stack([{label:"São Paulo",value:sp.late,color:"blue"},{label:"Rio de Janeiro",value:rj.late,color:"amber"},{label:"All other states",value:c.other,color:"gray"}],o.late),
    element("div","kpi-value",pct(c.share)),
    element("p","muted",n(c.combined)+" of "+n(o.late)+" distinct late orders are in these two states."));
  set("seller-stats",kpi("Qualified sellers",n(d.seller.qualified),"Minimum "+d.seller.minimumEligible+" eligible attributed orders"),
    kpi("Sellers with late orders",n(d.seller.withLate),"Of qualified sellers"),
    kpi("Top 10 share",pct(percent(d.seller.top10LateAttributions,d.seller.lateAttributions)),n(d.seller.top10LateAttributions)+" / "+n(d.seller.lateAttributions)+" late attributions"));
  renderReviewHeatmap(d);
  set("review-coverage",...d.reviews.map(g=>bar(g.group,g.usable/g.eligible*100,100,pct(percent(g.usable,g.eligible)),n(g.eligible-g.usable)+" without usable review · "+n(g.eligible)+" eligible")));
  const updateTarget=()=>{
    const result=deliveryTarget(o,Number(get("target-rate").value));
    get("target-display").textContent=result.target+"%";
    set("scenario-results",
      kpi("Required additional on-time orders",n(result.additional),"Same eligible population"),
      kpi("Remaining late orders",n(result.remainingLate),"At or above the target"),
      kpi("Late orders to recover",pct(result.recoveryPercent),"Share of historical late orders"));
  };
  get("target-rate").addEventListener("input",updateTarget);updateTarget();
  const totalRows=d.sourceRows.reduce((s,r)=>s+r.rows,0);
  set("source-rows",table(["Source","Rows"],d.sourceRows.map(r=>[r.name,n(r.rows)]),["Total staged records",n(totalRows)]),
    element("p","note","Historical purchase cohorts: "+d.snapshot.period+"."));
  const warnings=element("ul","quality-list");d.quality.warnings.forEach(w=>warnings.append(element("li",null,w)));
  set("quality-results",element("div","quality-status","Validation: "+d.snapshot.validationStatus),
    element("p",null,d.quality.reconciliationPassed+"/"+d.quality.reconciliationTotal+" independent Python-to-SQL checks passed; no failed validation checks."),
    table(["Excluded cohort","Orders"],[["Delivery status",n(o.all-o.eligible)],["Delivery duration",n(o.all-o.durationEligible)]]),
    warnings,element("p","note","Validation run #"+d.snapshot.validationRun+". Exclusions and warnings are retained, not converted to zero."));
}

const brl = new Intl.NumberFormat("en-US",{style:"currency",currency:"BRL",maximumFractionDigits:2});
const currency = value => value==null?"Not available":brl.format(value);
const add = rows => rows.reduce((a,b)=>a+b,0);
const pretty = value => value.replaceAll("_"," ").replace(/\b\w/g,c=>c.toUpperCase());
function tableScroll(headers,rows) {
  const wrap=element("div","scroll-table");wrap.append(table(headers,rows));return wrap;
}
function lineChart(rows,key,format,title,exactFormat=format) {
  const wrap=element("div","trend-wrap");
  const points=rows.map((r,i)=>({label:r.month,value:r[key],i}));
  const values=points.filter(p=>p.value!==null && Number.isFinite(p.value));
  if(!values.length){wrap.append(element("p","muted","No measured values in this period."));return wrap;}
  const W=700,H=245,L=70,R=18,T=20,B=40;
  const maximum=Math.max(1,...values.map(p=>p.value));
  const x=i=>L+i/Math.max(1,points.length-1)*(W-L-R);
  const y=v=>H-B-v/maximum*(H-T-B);
  const svg=svgEl("svg",{viewBox:"0 0 "+W+" "+H,class:"trend-svg",role:"img","aria-label":title+". Values are provided in the accompanying table."});
  for(let i=0;i<=4;i++){
    const value=maximum*i/4,py=y(value);
    svg.append(svgEl("line",{x1:L,y1:py,x2:W-R,y2:py,class:"plot-grid"}),
      svgEl("text",{x:L-8,y:py+4,"text-anchor":"end",class:"plot-tick"},format(value)));
  }
  const step=Math.max(1,Math.ceil(points.length/6));
  let path="",previous=null;
  for(const p of points){
    const valid=p.value!==null&&Number.isFinite(p.value);
    if(valid){
      const adjacent=previous!==null&&p.i===previous+1&&((Number(p.label.slice(0,4))*12+Number(p.label.slice(5)))-(Number(points[previous].label.slice(0,4))*12+Number(points[previous].label.slice(5))))===1;
      path+=(adjacent?"L":"M")+x(p.i)+" "+y(p.value)+" ";
      previous=p.i;
    }else previous=null;
    if(p.i%step===0||p.i===points.length-1)svg.append(svgEl("text",{x:x(p.i),y:H-12,"text-anchor":"middle",class:"plot-tick"},p.label));
  }
  svg.append(svgEl("path",{d:path,fill:"none",stroke:"var(--blue)","stroke-width":"3","stroke-linecap":"round","stroke-linejoin":"round"}));
  for(const p of values){
    const dot=svgEl("circle",{cx:x(p.i),cy:y(p.value),r:3.5,class:"plot-point"});
    dot.append(svgEl("title",{},p.label+" · "+exactFormat(p.value)));svg.append(dot);
  }
  const details=element("details","chart-data");
  details.append(element("summary",null,"View chart data"),tableScroll(["Month",title],points.map(p=>[p.label,p.value===null?"—":exactFormat(p.value)])));
  wrap.append(svg,details);return wrap;
}
function showCommercial(b) {
  if(!b)return;
  const months=b.monthly.map(r=>r.month).sort();
  if(!months.length)return;
  const first=months[0],last=months.at(-1);
  for(const id of ["sales-start","sales-end"]){
    get(id).replaceChildren(...months.map(m=>{const option=element("option",null,m);option.value=m;return option;}));
  }
  get("sales-start").value=first;get("sales-end").value=last;
  const draw=()=>{
    const start=get("sales-start").value,end=get("sales-end").value;
    if(start>end){get("sales-range-note").textContent="Choose a start month no later than the end month.";return;}
    const result=commercialSlice(b,start,end);
    get("sales-range-note").textContent=start+" through "+end+" · "+n(result.orders)+" eligible commercial orders. Boundary months may be incomplete.";
    set("sales-kpis",kpi("Merchandise value",result.orders?currency(result.merchandise):"—","Excludes freight; not marketplace revenue"),
      kpi("Commercial orders",n(result.orders),"Delivered orders with complete item values"),
      kpi("Merchandise AOV",currency(result.aov),"Merchandise value / eligible orders"),
      kpi("Freight value",result.orders?currency(result.freight):"—","Customer-facing freight charges, not logistics cost"),
      kpi("Gross order value",result.orders?currency(result.merchandise+result.freight):"—","Merchandise + freight; not payments or profit"),
      kpi("Freight / merchandise",pct(result.freightShare),"Charges relative to merchandise value"));
    set("sales-trend",lineChart(result.monthly,"merchandise",v=>v>=1000?"R$"+fixed(v/1000,0)+"k":currency(v),"Merchandise value",currency));
    const max=result.categories[0]?.merchandise??0;
    set("sales-pareto",...(result.categories.length?result.categories.slice(0,12).map(r=>bar(pretty(r.category),r.merchandise,max,currency(r.merchandise),n(r.items)+" items · "+pct(r.cumulativeShare)+" cumulative share")):[element("p","muted","No eligible categories in this period.")]));
    const byMonth=new Map(b.monthly.map(r=>[r.month,r]));
    const index=m=>Number(m.slice(0,4))*12+Number(m.slice(5));
    const prior=m=>{const i=index(m)-2;return String(Math.floor(i/12)).padStart(4,"0")+"-"+String(i%12+1).padStart(2,"0");};
    set("sales-growth",tableScroll(["Month","Merchandise","MoM"],result.monthly.map(r=>{
      const previous=byMonth.get(prior(r.month))?.merchandise;
      const growth=previous>0&&r.merchandise!==null?100*(r.merchandise/previous-1):null;
      return [r.month,currency(r.merchandise),growth===null?"—":fixed(growth)+"%"];
    })));
    const regions=new Map();
    for(const r of b.regions.filter(r=>r.month>=start&&r.month<=end)){
      const g=regions.get(r.state)||{state:r.state,orders:0,merchandise:0,eligible:0,late:0};
      g.orders+=r.orders;g.merchandise+=Math.round(r.merchandise*100);g.eligible+=r.eligible;g.late+=r.late;regions.set(r.state,g);
    }
    set("sales-states",tableScroll(["State","Orders","Merchandise","Late rate"],[...regions.values()].sort((a,b)=>b.merchandise-a.merchandise).map(r=>[r.state,n(r.orders),currency(r.merchandise/100),r.eligible>=30?pct(percent(r.late,r.eligible)):"— (<30)"])));
  };
  get("sales-start").addEventListener("change",()=>{
    if(get("sales-start").value>get("sales-end").value)get("sales-end").value=get("sales-start").value;
    draw();
  });
  get("sales-end").addEventListener("change",()=>{
    if(get("sales-end").value<get("sales-start").value)get("sales-start").value=get("sales-end").value;
    draw();
  });
  get("sales-reset").addEventListener("click",()=>{get("sales-start").value=first;get("sales-end").value=last;draw();});
  set("sales-exclusions",tableScroll(["Reason","Orders"],Object.entries(b.exclusions).map(([reason,count])=>[pretty(reason),n(count)])));
  draw();get("sales-unavailable").hidden=true;get("sales-content").hidden=false;
}
function showCustomers(b){
  if(!b)return;
  const o=b.overview;
  set("customer-kpis",kpi("Identified customers",n(o.customers),"Distinct cross-order customer identity"),
    kpi("Repeat customers",n(o.repeat),"At least two eligible commercial orders"),
    kpi("Repeat purchase rate",pct(percent(o.repeat,o.customers)),n(o.missingCustomerOrders)+" orders lack customer identity"));
  get("rfm-context").textContent="RFM as of "+(o.asOf??"unavailable")+". Recency: 90 days; frequency: one vs repeat; monetary value: relative to the population median. Snapshot behavior, not lifetime customer value.";
  set("rfm-segments",tableScroll(["Segment","Monetary band","Customers","Orders","Merchandise"],b.segments.map(r=>[r.segment,r.band,n(r.customers),n(r.orders),currency(r.merchandise)])));
  const matrix=element("table","cohort-table");
  const head=element("thead"),hr=element("tr");
  const offsets=Array.from({length:Math.min(13,1+Math.max(0,...b.cohorts.map(r=>r.offset)))},(_,i)=>i);
  ["Cohort","Size",...offsets.map(i=>"M"+i)].forEach(label=>{const cell=element("th",null,label);cell.scope="col";hr.append(cell);});
  head.append(hr);matrix.append(head);
  const body=element("tbody");
  const periods=[...new Set(b.cohorts.map(r=>r.month))].sort();
  const cells=new Map(b.cohorts.map(r=>[r.month+":"+r.offset,r]));
  for(const m of periods){
    const first=cells.get(m+":0");
    if(!first)continue;
    const tr=element("tr"),th=element("th",null,m);th.scope="row";
    tr.append(th,element("td",null,n(first.size)));
    for(const offset of offsets){
      const r=cells.get(m+":"+offset);
      const withheld=r&&r.active===null;
      const td=element("td",r&&!withheld?heatClass(percent(r.active,r.size)):"heat-na",
        withheld?"Withheld":r?pct(percent(r.active,r.size)):"—");
      if(withheld)td.title="Observed cell suppressed by the small-count publication rule";
      else if(r)td.title=n(r.active)+" / "+n(r.size)+" customers";
      tr.append(td);
    }
    body.append(tr);
  }
  matrix.append(body);
  set("cohort-matrix",periods.length?matrix:element("p","muted","No cohorts meet the publication threshold."));
  get("customer-unavailable").hidden=true;get("customer-content").hidden=false;
}
function showStages(b){
  if(!b)return;
  const groups=["On time","Late","Unclassified"];
  const fields=["approval_hours","dispatch_hours","transit_hours"];
  const rows=groups.map(label=>{
    const group=b.stages.filter(r=>r.class===label),eligible=add(group.map(r=>r.eligible));
    return [label,n(eligible),...fields.map(key=>eligible?fixed(add(group.map(r=>r[key]))/eligible)+" h":"—")];
  });
  set("stage-chart",tableScroll(["Delivery class","Complete stage records","Purchase → approval","Approval → dispatch","Dispatch → delivery"],rows));
  set("stage-exclusions",tableScroll(["Stage cohort","Orders"],Object.entries(b.stageExclusions).map(([reason,count])=>[reason?pretty(reason):"Complete, monotonic timestamps",n(count)])));
  get("stages-unavailable").hidden=true;get("stages-content").hidden=false;
}
function showForecast(b){
  if(!b)return;
  const f=b.forecast;
  if(f.status!=="evaluated"){
    get("forecast-unavailable").textContent="Forecast not evaluated: "+pretty(f.status)+". "+n(f.observations)+" interior months available.";return;
  }
  const h=f.holdout[f.selected_model];
  set("forecast-kpis",kpi("Selected model",pretty(f.selected_model),"Selected using earlier validation folds"),
    kpi("Holdout MAE",fixed(h.mae,0)+" orders",n(h.observations)+" rolling one-step folds"),
    kpi("Holdout WAPE",h.wape===null?"—":pct(h.wape*100),"Absolute error / actual demand"),
    kpi("Historical next month",n(Math.round(f.next_orders))+" orders",f.next_month+" · not current demand"));
  set("forecast-trend",lineChart(f.history,"orders",v=>n(Math.round(v)),"Orders placed"));
  set("forecast-models",tableScroll(["Model","Validation MAE","Holdout MAE","Holdout WAPE"],Object.entries(f.validation).map(([model,score])=>[pretty(model)+(model===f.selected_model?" (selected)":""),fixed(score.mae),fixed(f.holdout[model].mae),f.holdout[model].wape===null?"—":pct(f.holdout[model].wape*100)])));
  set("forecast-holdout",tableScroll(["Month","Actual","Predicted"],f.holdout_rows.map(r=>[r.month,n(r.actual),n(Math.round(r.predicted))])));
  get("forecast-unavailable").hidden=true;get("forecast-content").hidden=false;
}
function routeDashboard(){
  const pages={
    overview:["Executive overview","A historical view of delivery performance and operational priorities."],
    sales:["Sales & products","Commercial performance, order value and category concentration."],
    delivery:["Logistics intelligence","Delivery reliability, promise windows and workflow-stage timing."],
    regions:["Regions & sellers","Regional risk and seller-level follow-up."],
    customers:["Customer intelligence","Review patterns, repeat purchases and observed retention."],
    forecast:["Demand forecasting","Compare historical demand forecasts and temporal holdout accuracy."],
    scenario:["Scenario planning","Explore hypothetical delivery targets without implying causal effects."],
    quality:["Data quality & evidence","Inspect source provenance, exclusions and analytical evidence."]
  };
  const requested=location.hash.slice(1);
  if(requested==="main" && document.querySelector(".navigation a[aria-current='page']"))return;
  const selected=Object.hasOwn(pages,requested)?requested:"overview";
  for(const section of document.querySelectorAll("#dashboard > section"))section.hidden=section.id!==selected;
  for(const link of document.querySelectorAll(".navigation a")){
    if(link.getAttribute("href")==="#"+selected)link.setAttribute("aria-current","page");
    else link.removeAttribute("aria-current");
  }
  get("page-title").textContent=pages[selected][0];get("page-description").textContent=pages[selected][1];
  document.title="DeliveryIQ | "+pages[selected][0];
}
function renderBusiness(d){
  const b=validateBI(d);
  get("snapshot-period").textContent=d.snapshot.period;
  get("snapshot-state").textContent=b?"Delivery run "+d.snapshot.validationRun+" · BI run "+b.provenance.validationRun+" · "+b.provenance.validationStatus:"Delivery reconciled · commercial export pending";
  showCommercial(b);showCustomers(b);showStages(b);showForecast(b);
  if(b){
    const o=b.overview;
    get("kpis").append(kpi("Merchandise value",currency(o.merchandise),"Eligible delivered orders; BRL"),
      kpi("Merchandise AOV",currency(o.orders?o.merchandise/o.orders:null),"Merchandise value / commercial orders"),
      kpi("Repeat purchase rate",pct(percent(o.repeat,o.customers)),"Identified commercial customers"));
  }
  window.addEventListener("hashchange",()=>{routeDashboard();if(Object.hasOwn({overview:1,sales:1,delivery:1,regions:1,customers:1,forecast:1,scenario:1,quality:1},location.hash.slice(1)))window.scrollTo({top:0});});
  routeDashboard();
}

function reportError(message,error) {
  console.error(message,error);
  const status=get("load-status");
  status.textContent=message;
  status.setAttribute("role","alert");
  status.hidden=false;
}
async function start() {
  let data;
  try {
    const response=await fetch(new URL("../data/snapshot.json?v=20261207.2",import.meta.url),{cache:"no-cache"});
    if(!response.ok)throw new Error("Snapshot HTTP "+response.status);
    data=validateSnapshot(await response.json());
  }catch(error) {
    reportError("The dashboard data could not be retrieved or validated. Please refresh the page or use the source repository.",error);
    return;
  }
  try {
    render(data);
    renderBusiness(data);
    get("dashboard").hidden=false;
    get("load-status").hidden=true;
  }catch(error) {
    reportError("The data was validated, but the dashboard could not be displayed. Please refresh the page.",error);
  }
}
start();
