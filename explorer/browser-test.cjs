// Browser integration test for the generated local document. No server or credentials.
'use strict';
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const { resolve } = require('node:path');
const fs = require('node:fs');
const url = pathToFileURL(resolve('docs/index.html')).href;
const out = resolve('work/screens');
fs.mkdirSync(out, {recursive:true});

async function test(browser,width,height) {
  const context = await browser.newContext({viewport:{width,height},acceptDownloads:true,offline:true});
  const page = await context.newPage();
  const errors = [];
  const axeFindings=new Set();
  page.setDefaultTimeout(15000);
  page.on('pageerror',e=>errors.push(String(e)));
  page.on('request', r=>{if(/^https?:/.test(r.url())) errors.push('Unexpected network dependency');});
  const by = id=>page.locator('#'+id);
  const nav = id=>page.locator('#rail [data-page="'+id+'"]').click();
  const text = async id=>(await by(id).textContent()).trim();
  const pick = val=>page.locator('[data-value="'+val+'"]').click();
  async function shot(name) {
    if(process.env.RP_AXE && ['inspector','coverage','benchmarks','certificate','guide'].includes(name)) {
      if(!await page.evaluate(()=>!!window.axe))await page.addScriptTag({path:require.resolve('axe-core/axe.min.js')});
      const violations=await page.evaluate(async()=>{
        const result=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}});
        return result.violations.map(v=>[v.id,v.impact,v.nodes.slice(0,3).map(n=>[n.target,n.failureSummary])]);
      });
      for(const v of violations)axeFindings.add(name+' '+JSON.stringify(v));
    }
    const report=await page.evaluate(async ()=>{
      await document.fonts.ready;
      const visible=nodes=>Array.from(nodes).filter(el=>el.offsetWidth&&el.offsetHeight);
      const boxes=visible(document.querySelectorAll('button, .stat, .stepper, .panel, .heading, .row, main, .overflow, #words li'));
      const overflow=boxes.filter(el=>el.scrollWidth>el.clientWidth+2).map(el=>el.id||el.className||el.textContent.slice(0,35));
      const svgText=[...document.querySelectorAll('.ruler svg text, #chart svg text')].filter(el=>el.getBoundingClientRect().width);
      const collisions=[];
      for(const [i,a] of svgText.entries())for(const b of svgText.slice(i+1)){
        const x=a.getBoundingClientRect(), y=b.getBoundingClientRect();
        if(Math.min(x.right,y.right)-Math.max(x.left,y.left)>0.5&&Math.min(x.bottom,y.bottom)-Math.max(x.top,y.top)>0.5)
          collisions.push([a.textContent,b.textContent]);
      }
      return {vw:innerWidth,scroll:document.documentElement.scrollWidth, overflow, collisions,notice:!document.getElementById('notice').hidden, font:[...document.fonts].some(f=>f.family.replaceAll('"','')==='Public Sans'&&f.status==='loaded')};
    });
    await page.screenshot({path:resolve(out,name+'-'+width+'.png'),animations:'disabled'});
    if(name==='inspector'&&width<1000)await page.screenshot({path:resolve(out,'full-'+width+'.png'),animations:'disabled',fullPage:true});
    assert.equal(report.scroll,report.vw,JSON.stringify(report));
    assert.equal(report.font,true,'Public Sans must load offline');
    assert.equal(report.notice,false,await text('notice'));
    assert.deepEqual(report.collisions,[]);
    // Hidden tooltip labels can extend beyond the narrow icon rail.
    assert.deepEqual(report.overflow.filter(x=>!['Inspector','Coverage','Benchmarks','Certificate'].includes(String(x).trim())),[]);
  }
  try {
    await page.goto(url);
    await shot('inspector');
    assert.equal(await text('return'),'0xb0000a9d');
    assert.match(await text('verdict'),/Quintic fallback/);
    assert.match(await text('summary'),/67,401/);
    assert.match(await text('detail'),/one ULP/);
    if(width<=1000){
      assert.equal(await text('quick-return'),'0xb0000a9d');
      const box=await by('quick').boundingBox();
      assert.ok(box && box.y+box.height<height-64,'return should appear on the first screen');
    }
    await by('challenge').click();
    assert.equal(await text('kind'),'Simulation');
    assert.equal(await text('quick-return'),'0xb0000a9e');
    assert.equal(await text('quick-verdict'),'Incorrect rounding');
    await shot('simulation');
    assert.equal(await text('return'),'0xb0000a9e');
    assert.equal(await text('verdict'),'Incorrect rounding');
    await page.reload();
    assert.equal(await text('kind'),'Simulation');
    await by('reset').click();
    await page.locator('[data-case="edge"]').click();
    assert.equal(await by('bits').inputValue(),'0x3827b675');
    await by('challenge').click();
    assert.equal(await text('verdict'),'Unguarded risk');
    await by('reset').click();
    await page.locator('[data-case="fast"]').click();
    assert.equal(await text('verdict'),'Cubic fast path');
    assert.equal(await by('prev').isDisabled(),true);
    await nav('proof');
    assert.match(await text('route'),/16 of 35 instructions/);
    assert.equal(await page.locator('#words .skipped li').count(),19);
    assert.equal(await page.locator('#words .guard li').count(),6);
    await nav('inspect');
    await by('next').click();
    assert.equal(await by('bits').inputValue(),'0x38000001');
    await by('bits').fill('38800000'); await by('bits').press('Enter');
    assert.equal(await by('invalid').isVisible(),true);
    await by('bits').fill('387fffff'); await by('bits').press('Enter');
    assert.equal(await by('next').isDisabled(),true);
    await page.locator('[data-case="repair"]').click();
    await pick('sampled'); await pick('off');
    assert.match(await text('summary'),/89,425/);
    await pick('expm1mx');
    assert.equal(await by('bits').inputValue(),'0x38000422');
    await pick('tight');
    assert.match(await text('summary'),/11,023/);
    await nav('coverage');
    await shot('coverage');
    assert.equal(await by('block-table').locator('tbody tr').count(),32);
    await by('metric').selectOption('3');
    await page.locator('.hits [data-block="0"]').press('ArrowRight');
    assert.equal(await page.locator('#block-info strong').textContent(),'Block 2');
    assert.equal(await page.locator('#block-info .mono').textContent(),'0x38040000 – 0x3807ffff');
    await page.locator('.hits [data-block="1"]').press('End');
    assert.equal(await page.locator('#block-info strong').textContent(),'Block 32');
    await page.locator('.hits [data-block="25"]').click();
    assert.equal(await page.locator('#block-info strong').textContent(),'Block 26');
    await by('find-case').click();
    assert.equal(await text('verdict'),'Quintic fallback');
    assert.ok(parseInt(await by('bits').inputValue(),16)>=0x38000000+25*262144);
    await nav('speed');
    await shot('benchmarks');
    if(width<=860){
      for(const choice of ['chain','errors','size','independent']){
        await pick(choice);
        assert.equal(await page.locator('#bench-table th:visible').count(),2);
        assert.ok(await by('bench-table').evaluate(el=>el.scrollWidth<=el.clientWidth+1),choice);
      }
    }
    await pick('wall');
    assert.match(await text('bench-intro'),/Wall time/);
    await nav('proof');
    await shot('certificate');
    assert.match(await text('route'),/39 of 39 instructions/);
    await by('words').scrollIntoViewIfNeeded();
    await shot('listing');
    const base='proofs/tight/expm1mx-off';
    assert.match(await text('cmd'),/proofs\/tight\/expm1mx-off\.bin/);
    for(const [id,ext] of [['json','.json'],['download-bin','.bin']]){
      const downloaded=page.waitForEvent('download');
      await by(id).click();
      assert.deepEqual(fs.readFileSync(await (await downloaded).path()),fs.readFileSync(base+ext));
    }
    await by('file').setInputFiles(base+'.bin');
    await page.waitForFunction(()=>document.querySelector('#match').textContent.startsWith('Exact byte match'));
    await by('file').setInputFiles('proofs/expm1mx-off.bin');
    await page.waitForFunction(()=>document.querySelector('#match').textContent.startsWith('Mismatch at'));
    await by('file').setInputFiles('proofs/expm1mx-fast.bin');
    assert.match(await text('match'),/Length mismatch/);
    await page.locator('footer [data-help]').click(); await by('guide').waitFor({state:'visible'});
    await shot('guide');
    await page.keyboard.press('Escape');
    await nav('inspect');
    await page.goto(url+'#inspect?target=__proto__&style=x&x=ffffffff&r=-1');
    await by('notice').waitFor({state:'visible'});
    assert.deepEqual(errors,[]);
    assert.deepEqual([...axeFindings],[]);
    console.log('PASS browser',width+'x'+height,'all views, simulation, input bounds, file match and downloads');
  } finally {
    if(errors.length)console.error(errors);
    if(axeFindings.size)console.error([...axeFindings]);
    await context.close();
  }
}

(async()=>{
  const executable = process.env.RP_BROWSER;
  const browser = await chromium.launch(executable ? {executablePath:executable,headless:true} : {channel:'chrome',headless:true});
  const failures=[];
  try{
    for(const [w,h] of [[1440,900],[768,1024],[390,844],[320,720]]){
      try{await test(browser,w,h);}catch(err){failures.push(err);console.error(w,err);}
    }
  } finally {await browser.close();}
  if(failures.length)process.exitCode=1;
})().catch(e=>{console.error(e);process.exitCode=1;});
