import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { percent, days, validateSnapshot, reviewBreakdown, concentration, promiseBands } from "../site/assets/metrics.mjs";

const data = JSON.parse(readFileSync(new URL("../site/data/snapshot.json",import.meta.url),"utf8"));
test("published snapshot reconciles",()=>{
  assert.equal(validateSnapshot(data),data);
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
  assert.ok(html.includes('./assets/app.mjs'));
  assert.ok(html.includes('./assets/styles.css'));
  assert.ok(!html.includes('iframe'));
  for (const key of ["orders","durationHours","daysLate","promise","regions","reviews","seller","sourceRows","quality","snapshot","schemaVersion"]) assert.ok(Object.hasOwn(data,key));
  assert.deepEqual(Object.keys(data).sort(),["orders","durationHours","daysLate","promise","regions","reviews","seller","sourceRows","quality","snapshot","schemaVersion"].sort());
});
