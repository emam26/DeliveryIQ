// Real browser smoke test, with the same project subpath as GitHub Pages.
import test from "node:test";
import assert from "node:assert/strict";
import {createServer} from "node:http";
import {readFile} from "node:fs/promises";
import {syntheticBI} from "./bi_fixture.mjs";
import {pathToFileURL} from "node:url";
const {chromium}=await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE).href);
const root=new URL("../site/",import.meta.url);
const prefix="/DeliveryIQ/";
const types={"index.html":"text/html","assets/app.mjs":"text/javascript","assets/metrics.mjs":"text/javascript","assets/styles.css":"text/css","data/snapshot.json":"application/json"};
test("desktop and mobile render DeliveryIQ at its project subpath",async()=>{
  const server=createServer(async(req,res)=>{
    try{
      const pathname=new URL(req.url,"http://localhost").pathname;
      if(pathname.endsWith("/favicon.ico")){res.writeHead(204).end();return;}
      if(!pathname.startsWith(prefix)){res.writeHead(404).end();return;}
      const file=pathname.slice(prefix.length)||"index.html";
      if(!Object.hasOwn(types,file)){res.writeHead(404).end();return;}
      res.writeHead(200,{"Content-Type":types[file]+"; charset=utf-8","Cache-Control":"no-cache"}).end(await readFile(new URL(file,root)));
    }catch(error){if(!res.headersSent)res.writeHead(500);res.end(String(error));}
  });
  await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
  const url="http://127.0.0.1:"+server.address().port+prefix;
  let browser;
  try {
    browser=await chromium.launch({headless:true});
    for(const viewport of [{width:1440,height:900},{width:1280,height:900},{width:390,height:844}]){
      const page=await browser.newPage({viewport});
      const errors=[];
      page.on("pageerror",error=>errors.push(error.message));
      page.on("console",message=>{if(message.type()==="error")errors.push(message.text());});
      try{
        await page.goto(url,{waitUntil:"networkidle"});
        try{await page.waitForSelector("#dashboard:not([hidden])",{timeout:10000});}
        catch(error){throw new Error("Dashboard not visible: "+await page.locator("#load-status").innerText()+"; browser errors: "+errors.join("; "),{cause:error});}
        assert.equal(await page.locator("#load-status").isVisible(),false);
        assert.match(await page.locator("#kpis").innerText(),/99,441/);
        assert.match(await page.locator("#kpis").innerText(),/93\.23%/);
        const openPage=async(name)=>{
          await page.locator('.navigation a[href="#'+name+'"]').click();
          await page.waitForSelector('#'+name+':not([hidden])',{state:"visible"});
          assert.equal(await page.locator("#dashboard > section:not([hidden])").count(),1);
          assert.equal(await page.locator('.navigation a[href="#'+name+'"]').getAttribute("aria-current"),"page");
          assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2),"Horizontal document overflow");
        };
        await openPage("regions");
        assert.equal(await page.locator("#regional-scatter svg circle").count(),3);
        await page.selectOption("#region-metric","rate");
        assert.match(await page.locator("#regions-chart .bar-row").first().innerText(),/Alagoas/);
        await openPage("customers");
        assert.equal(await page.locator("#review-chart .heat-cell").count(),6);
        assert.match(await page.locator("#review-chart").innerText(),/53\.77%/);
        await openPage("delivery");
        assert.match(await page.locator("#promise-insight").innerText(),/16\.90%/);
        await page.selectOption("#promise-sort","rate");
        assert.match(await page.locator("#promise-chart .bar-row").first().innerText(),/Under 3 days/);
        await openPage("scenario");
        const slider=page.locator("#target-rate");
        await slider.focus();
        await slider.press("End");
        for(let i=0;i<4;i++)await slider.press("ArrowLeft");
        assert.match(await page.locator("#target-display").innerText(),/98%/);
        assert.match(await page.locator("#scenario-results").innerText(),/4,605/);
        await openPage("sales");
        const base=JSON.parse(await readFile(new URL("data/snapshot.json",root),"utf8"));
        if(base.bi==null)assert.equal(await page.locator("#sales-unavailable").isVisible(),true);
        await openPage("forecast");
        await page.goBack();
        await page.waitForSelector("#sales:not([hidden])",{state:"visible"});
        assert.equal(await page.locator('.navigation a[href="#sales"]').getAttribute("aria-current"),"page");
        await page.goForward();
        await page.waitForSelector("#forecast:not([hidden])",{state:"visible"});
        const overviewLink=page.locator('.navigation a[href="#overview"]');
        await overviewLink.focus();
        await overviewLink.press("Enter");
        await page.waitForSelector("#overview:not([hidden])",{state:"visible"});
        assert.equal(await overviewLink.getAttribute("aria-current"),"page");
        assert.deepEqual(errors,[]);
      }finally{await page.close();}
    }
    // Exercise the populated commercial views using a synthetic, intercepted fixture.
    // This fixture is never written into the deployed site.
    const base=JSON.parse(await readFile(new URL("data/snapshot.json",root),"utf8"));
    for(const viewport of [{width:1440,height:900},{width:1280,height:900},{width:390,height:844}]){
      const page=await browser.newPage({viewport});
      const errors=[];page.on("pageerror",error=>errors.push(error.message));
      try{
        await page.route("**/data/snapshot.json*",route=>route.fulfill({
          contentType:"application/json",body:JSON.stringify({...base,bi:syntheticBI(base)})
        }));
        await page.goto(url+"#sales",{waitUntil:"networkidle"});
        await page.waitForSelector("#sales-content:not([hidden])",{state:"visible"});
        assert.match(await page.locator("#sales-kpis").innerText(),/1,000/);
        await page.selectOption("#sales-start","2018-02");
        await page.selectOption("#sales-end","2018-03");
        assert.match(await page.locator("#sales-kpis").innerText(),/700/);
        assert.match(await page.locator("#sales-range-note").innerText(),/70 eligible/);
        await page.locator("#sales-reset").click();
        assert.match(await page.locator("#sales-kpis").innerText(),/1,000/);
        await page.locator('.navigation a[href="#customers"]').click();
        await page.waitForSelector("#customer-content:not([hidden])",{state:"visible"});
        assert.match(await page.locator("#cohort-matrix").innerText(),/Withheld/);
        await page.locator('.navigation a[href="#delivery"]').click();
        await page.waitForSelector("#stages-content:not([hidden])",{state:"visible"});
        assert.match(await page.locator("#stage-chart").innerText(),/On time/);
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+2));
        assert.deepEqual(errors,[]);
      }finally{await page.close();}
    }
    const page=await browser.newPage();
    try{
      await page.route("**/data/snapshot.json*",route=>route.fulfill({status:503,body:"Unavailable"}));
      await page.goto(url,{waitUntil:"networkidle"});
      await page.waitForSelector("#load-status[role=alert]");
      assert.match(await page.locator("#load-status").innerText(),/could not be retrieved or validated/);
      assert.equal(await page.locator("#dashboard").isVisible(),false);
    }finally{await page.close();}
  }finally{
    if(browser)await browser.close();
    await new Promise(resolve=>server.close(resolve));
  }
});
