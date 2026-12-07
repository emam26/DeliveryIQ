// Deliberately synthetic extension for automated tests. Never copy to site/data.
export function syntheticBI(base) {
  const months=["2018-01","2018-02","2018-03","2018-04"];
  const commercial=[20,40,30,10], population=[20,40,30,base.orders.all-90];
  const monthly=months.map((month,i)=>({month,orders:commercial[i],all_orders:population[i],merchandise:commercial[i]*10,freight:commercial[i]}));
  const categories=monthly.flatMap(r=>[
    {month:r.month,category:"category_a",merchandise:r.merchandise*.6,freight:r.freight*.6,items:r.orders*2},
    {month:r.month,category:"category_b",merchandise:r.merchandise*.4,freight:r.freight*.4,items:r.orders},
  ]);
  const regions=monthly.map(r=>({month:r.month,state:"SP",orders:r.orders,merchandise:r.merchandise,freight:r.freight,eligible:r.orders,late:0}));
  const stages=months.slice(0,3).map((month,i)=>({month,class:"On time",all:population[i],eligible:population[i],approval_hours:population[i],dispatch_hours:population[i]*2,transit_hours:population[i]*3}));
  for(const [label,count,eligible] of [
    ["On time",base.orders.onTime-90,base.orders.onTime-90],
    ["Late",base.orders.late,base.orders.late],
    ["Unclassified",base.orders.all-base.orders.eligible,0],
  ]) stages.push({month:months[3],class:label,all:count,eligible,approval_hours:eligible,dispatch_hours:eligible*2,transit_hours:eligible*3});
  return {
    schemaVersion:1,
    provenance:{snapshotId:base.snapshot.id,manifestSha256:base.snapshot.manifestSha256,validationRun:base.snapshot.validationRun,validationStatus:base.snapshot.validationStatus,biChecks:7,reconciliation:"passed",rawOrdersReconciled:base.orders.all},
    overview:{orders:100,excluded:base.orders.all-100,merchandise:1000,freight:100,customers:95,repeat:5,asOf:"2018-04-30",missingCustomerOrders:0,missingPurchaseMonth:0},
    exclusions:{not_delivered:base.orders.all-base.orders.delivered,missing_items:base.orders.delivered-100},
    monthly,categories,regions,
    cohorts:[{month:"2018-02",offset:0,size:40,active:40},{month:"2018-02",offset:1,size:40,active:null}],
    segments:[{segment:"Active repeat",band:"Higher value",customers:5,orders:10,merchandise:100},{segment:"Recent single purchase",band:"Lower value",customers:90,orders:90,merchandise:900}],
    stages,stageExclusions:{"":base.orders.eligible,missing_stage_timestamp:base.orders.all-base.orders.eligible},
    forecast:{status:"insufficient_history",observations:2},
  };
}
