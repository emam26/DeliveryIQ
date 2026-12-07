import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { percent, days, validateSnapshot, reviewBreakdown, concentration, promiseBands, shortPromiseComparison, regionalRisk, reviewHeatmap, deliveryTarget, validateBI, commercialSlice } from "../site/assets/metrics.mjs";

import { syntheticBI } from "./bi_fixture.mjs";

const data = JSON.parse(readFileSync(new URL("../site/data/snapshot.json",import.meta.url),"utf8"));
test("published snapshot reconciles",()=>{
  assert.equal(validateSnapshot(data),data);
  validateBI(data);
  assert.equal(data.orders.all,99441);
  assert.equal(percent(data.orders.onTime,data.orders.eligible).toFixed(2),"93.23");
  assert.equal(data.orders.all-data.orders.eligible,2971);
  assert.equal(data.orders.all-data.orders.durationEligible,2965);
  assert.equal(days(data.durationHours.p90).toFixed(2),"23.10");
  assert.equal(concentration(data).combined,3315);
  assert.equal(concentration(data).share.toFixed(2),"50.73");
  assert.equal(data.sourceRows.reduce((sum,r)=>sum+r.rows,0),446802);
});
test("selected review distribution uses usable-review denominators",()=>{
  for(const group of data.reviews) {
    const rows=reviewBreakdown(group);
    assert.equal(rows.reduce((sum,row)=>sum+row.value,0),group.usable);
  }
  assert.equal(percent(data.reviews[1].oneStar,data.reviews[1].usable).toFixed(2),"53.77");
  assert.equal(percent(data.reviews[0].oneStar,data.reviews[0].usable).toFixed(2),"6.62");
});
test("promise sorting retains all cohorts and does not mutate inputs",()=>{
  const initial=JSON.stringify(data.promise.bands);
  assert.equal(promiseBands(data,"rate")[0].label,"Under 3 days");
  assert.equal(promiseBands(data,"volume")[0].label,"21+ days");
  assert.equal(promiseBands(data,"window").length,5);
  assert.equal(JSON.stringify(data.promise.bands),initial);
  assert.equal(percent(0,0),null);
});
test("corrupt or incomplete evidence is rejected",()=>{
  const wrong=structuredClone(data);wrong.orders.late++;
  assert.throws(()=>validateSnapshot(wrong));
  const wrongReview=structuredClone(data);wrongReview.reviews[0].usable=0;
  assert.throws(()=>validateSnapshot(wrongReview));
  const badBand=structuredClone(data);badBand.promise.bands[0].late++;
  assert.throws(()=>validateSnapshot(badBand));
  const badQA=structuredClone(data);badQA.quality.failedChecks=1;
  assert.throws(()=>validateSnapshot(badQA));
});
test("only the allowlisted static files are published",()=>{
  const root=new URL("../site/",import.meta.url);
  assert.deepEqual(readdirSync(root,{recursive:true}).sort(),[
    ".nojekyll","assets","assets/app.mjs","assets/metrics.mjs","assets/styles.css","data","data/snapshot.json","index.html"
  ].sort());
  const html=readFileSync(new URL("index.html",root),"utf8");
  assert.ok(html.includes('./assets/app.mjs?v=20261207.2'));
  assert.ok(html.includes('./assets/styles.css?v=20261207.2'));
  assert.ok(!html.includes('iframe'));
  for (const key of ["orders","durationHours","daysLate","promise","regions","reviews","seller","sourceRows","quality","snapshot","schemaVersion","bi"]) assert.ok(Object.hasOwn(data,key));
  assert.deepEqual(Object.keys(data).sort(),["orders","durationHours","daysLate","promise","regions","reviews","seller","sourceRows","quality","snapshot","schemaVersion","bi"].sort());
});

test("short promise comparison reconciles to eligible delivery counts",()=>{
  const result=shortPromiseComparison(data);
  assert.equal(result.short.eligible,1260);
  assert.equal(result.short.late,213);
  assert.equal(result.other.eligible,95210);
  assert.equal(result.other.late,6321);
  assert.equal(result.short.eligible+result.other.eligible,data.orders.eligible);
  assert.equal(result.short.late+result.other.late,data.orders.late);
  assert.ok(result.rateDifference>0);
});
test("regional scatter retains documented points and global benchmark",()=>{
  const result=regionalRisk(data);
  assert.equal(result.rows.length,3);
  assert.equal(result.rows.find(r=>r.code==="SP").late,1820);
  assert.equal(result.rows.find(r=>r.code==="RJ").rate,12.11);
  assert.equal(result.benchmark.toFixed(2),"6.77");
});
test("review heatmap uses conditional counts and rates",()=>{
  const result=reviewHeatmap(data);
  for(const row of result.rows){
    assert.equal(row.cells.reduce((total,c)=>total+c.count,0),row.usable);
    assert.ok(Math.abs(row.cells.reduce((total,c)=>total+c.share,0)-100)<1e-8);
  }
  assert.equal(result.rows[1].cells[0].share.toFixed(2),"53.77");
  assert.equal(result.oneStarGap.toFixed(1),"47.2");
  assert.equal(result.oneStarRatio.toFixed(1),"8.1");
});
test("every direct dashboard DOM target exists in the static document",()=>{
  const root=new URL("../site/",import.meta.url);
  const html=readFileSync(new URL("index.html",root),"utf8");
  const app=readFileSync(new URL("assets/app.mjs",root),"utf8");
  const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
  assert.equal(ids.length,new Set(ids).size);
  for(const m of app.matchAll(/(?:get|set)\("([^"]+)"/g))assert.ok(ids.includes(m[1]),"Missing target: "+m[1]);
});

test("dashboard uses one explicit asset revision",()=>{
  const root=new URL("../site/",import.meta.url);
  const html=readFileSync(new URL("index.html",root),"utf8");
  const app=readFileSync(new URL("assets/app.mjs",root),"utf8");
  const revision=html.match(/assets\/app\.mjs\?v=([^"]+)/)?.[1];
  assert.ok(revision);
  assert.ok(html.includes("assets/styles.css?v="+revision));
  assert.ok(app.includes("./metrics.mjs?v="+revision));
  assert.ok(app.includes("../data/snapshot.json?v="+revision));
});

test("fixed-denominator target math",()=>{
  assert.deepEqual(deliveryTarget({eligible:100,onTime:90,late:10},95),
    {target:95,additional:5,remainingLate:5,recoveryPercent:50});
  assert.equal(deliveryTarget(data.orders,95).additional,1711);
  assert.equal(deliveryTarget(data.orders,90).additional,0);
  assert.equal(deliveryTarget(data.orders,100).remainingLate,0);
  assert.throws(()=>deliveryTarget(data.orders,101));
});

test("optional commercial data preserves the historical baseline",()=>{
  assert.equal(validateBI({...data,bi:null}),null);
  const b=syntheticBI(data);
  assert.equal(validateBI({...data,bi:b}),b);
  const result=commercialSlice(b,"2018-02","2018-03");
  assert.equal(result.orders,70);
  assert.equal(result.merchandise,700);
  assert.equal(result.aov,10);
  assert.equal(result.freightShare,10);
  assert.equal(result.categories[0].cumulativeShare,60);
  assert.equal(result.categories[1].cumulativeShare,100);
  assert.throws(()=>commercialSlice(b,"2018-04","2018-03"));
});
test("Pareto ties share the same cumulative endpoint and zero totals are undefined",()=>{
  const b=syntheticBI(data);
  const equal={...b,categories:b.categories.map(r=>({...r,merchandise:b.monthly.find(m=>m.month===r.month).merchandise/2}))};
  assert.deepEqual(commercialSlice(equal,"2018-02","2018-03").categories.map(r=>r.cumulativeShare),[100,100]);
  const zero={...b,monthly:b.monthly.map(r=>({...r,merchandise:0})),categories:b.categories.map(r=>({...r,merchandise:0}))};
  assert.ok(commercialSlice(zero,"2018-02","2018-03").categories.every(r=>r.cumulativeShare===null));
});
test("small cohort cells are rejected unless withheld; observed zero remains distinct",()=>{
  const b=syntheticBI(data);
  assert.equal(validateBI({...data,bi:b}).cohorts[1].active,null);
  for(const active of [1,29,30,39]) {
    const bad={...b,cohorts:[b.cohorts[0],{...b.cohorts[1],active}]};
    assert.throws(()=>validateBI({...data,bi:bad}));
  }
  for(const active of [0,40]) {
    const valid={...b,cohorts:[b.cohorts[0],{...b.cohorts[1],active}]};
    assert.equal(validateBI({...data,bi:valid}).cohorts[1].active,active);
  }
});
test("wrong snapshot, amount, or unexpected private field blocks BI publication",()=>{
  const b=syntheticBI(data);
  for(const corrupt of [
    {...b,provenance:{...b.provenance,manifestSha256:"b".repeat(64)}},
    {...b,overview:{...b.overview,merchandise:1001}},
    {...b,categories:[{...b.categories[0],customer_id:"private"},...b.categories.slice(1)]},
    {...b,cohorts:[{month:"2018-02",offset:1,size:40,active:41}]}
  ])assert.throws(()=>validateBI({...data,bi:corrupt}));
});
