// No packages, no execution of the AArch64 bytes. Run from the repository root.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const RP = require('./arithmetic.js');
const html = fs.readFileSync('docs/index.html','utf8');
const db = JSON.parse(html.split('<script type="application/json" id="records">')[1].split('</script>')[0]);
const exhaustive = process.argv[2] === '--exhaustive';
const direct = exhaustive || process.argv.includes('--oracles');
const only = exhaustive ? process.argv[3] : undefined;
if(only) assert.ok(['log1pmx','expm1mx'].includes(only));
const cursors = new Set([RP.LO,RP.END-1,0x380005a4,0x380005a2,0x38000422,0x3827b675,
  0x38206308,0x3844d544,0x380b6d67]);
for (let i=0;i<32;i++) {
  const x=RP.LO+i*2**18;
  for (const pos of [x,x+1,x+2**17,x+2**18-1]) cursors.add(pos);
}
// Deterministic samples span the whole domain. Every archived guard witness
// and its neighbors are included, independently of the pseudo-random sample.
let seed=0x12345678;
for(let i=0;i<8192;i++){
  seed=(Math.imul(seed,1664525)+1013904223)>>>0;
  cursors.add(RP.LO+(seed>>>9));
}
for(const target of ['log1pmx','expm1mx']){
  const lines=fs.readFileSync('proofs/tight/'+target+'.grid','utf8').trim().split('\n');
  assert.equal(lines.length,162);
  for(const row of lines.slice(1)){
    const center=RP.parse(row);
    for(let u=center-1;u<=center+1;u++)if(u>=RP.LO&&u<RP.END)cursors.add(u);
  }
}
for(const invalid of ['', 'NaN', '0x38', '37ffffff', '38800000', '0x380000000', '-38000000', '3800000g', '38000000x', '00000000', '7f800000', 'ff800000', '80000000']) {
  assert.throws(()=>RP.parse(invalid));
}
assert.equal(RP.parse(' 0X380005A4 '),0x380005a4);
assert.equal(RP.parse('387fffff'),RP.END-1);
assert.equal(RP.round(5n,2),4n);
assert.equal(RP.round(7n,2),8n);
assert.equal(RP.round(-5n,2),-4n);
assert.equal(RP.round(-7n,2),-8n);
assert.equal(Object.keys(db.kernels).length,8);
const oracles = {};
if(direct) {
  const hashes=fs.readFileSync('results/oracles.sha256','utf8');
  for(const name of ['log1pmx','expm1mx']){
    const path='work/'+name+'.oracle';
    const stream=fs.readFileSync(path);
    assert.ok(hashes.includes(crypto.createHash('sha256').update(stream).digest('hex')+'  '+path));
    oracles[name]=stream;
  }
}
let checks=0;
for (const [key,k] of Object.entries(db.kernels)) {
  if (only && k.target !== only) continue;
  const raw=Buffer.from(k.body,'hex');
  assert.deepEqual(raw,fs.readFileSync(k.base+'.bin'));
  assert.equal(k.record,fs.readFileSync(k.base+'.json','utf8'));
  assert.equal(k.sha,crypto.createHash('sha256').update(raw).digest('hex'));
  assert.equal(k.blocks.length,32);
  assert.equal(raw.length,k.mode==='fast'?140:156);
  assert.equal(k.asm.length,raw.length / 4);
  assert.equal(k.asm[k.guard+5],'b.hi .Lresult');
  assert.equal(k.asm.at(-1),'ret');
  if(exhaustive){
    const start = Date.now();
    for(let b=0;b<32;b++){
      const first=RP.LO+b*2**18, last=first+2**18;
      let slow=0,wrong=0,risks=0,error=0,clear=Infinity;
      for(let x=first;x<last;x++){
        const tr=RP.trace(k,x);
        if(tr.result!==oracles[k.target].readUInt32LE((x-RP.LO)*4)){
          assert.fail(key+' disagrees with MPFR at '+RP.hex(x));
        }
        if(tr.fallback)slow++;
        else clear=Math.min(clear,tr.distance-tr.error);
        wrong+=Number(tr.cubic!==tr.target);
        risks+=Number(tr.risk);
        error=Math.max(error,tr.error);
      }
      // Distance is integral in binary64 ulps. Subtracting ceil(error)
      // thus gives floor(clearance), as in the standalone replay.
      assert.deepEqual([slow,wrong,risks,error,clear],k.blocks[b],key+' block '+b);
    }
    console.log('PASS complete',key,RP.N,'MPFR returns and all 32 block records in',Date.now()-start,'ms');
  }
  for(const bits of cursors){
    const t=RP.trace(k,bits);
    assert.equal(t.result,t.target);
    assert.equal(t.fallback,Math.abs(t.delta)<=k.graph[2]);
    assert.equal(t.riskMiss,false);
    if (direct) assert.equal(t.result,oracles[k.target].readUInt32LE((bits-RP.LO)*4));
    checks++;
  }
  const input=k.target==='log1pmx'?0x380005a4:0x38000422;
  const t=RP.trace(k,input);
  assert.ok(t.fallback&&t.risk&&!t.mismatch);
  assert.equal(Math.abs(t.cubic-t.result),1);
  assert.equal(RP.trace(k,input,Math.abs(t.delta)-1).mismatch,true);
  if(k.target==='log1pmx'){
    assert.equal(t.result,0xb0000a9d);
    assert.equal(t.bin,k.style==='tight'?32809:32785);
  }
  if(k.style==='tight'){
    const bits=k.target==='log1pmx'?0x3827b675:0x38206308;
    const on=RP.trace(k,bits),off=RP.trace(k,bits,on.radius-1);
    assert.ok(on.risk&&on.fallback&&off.riskMiss&&!off.mismatch);
  }
  assert.equal(RP.trace(k,RP.LO).fallback,false);
  for(const bad of [-1,NaN,1.25,2048])assert.throws(()=>RP.trace(k,input,bad));
  for(const bad of [RP.LO-1,RP.END,Infinity])assert.throws(()=>RP.trace(k,bad));
  console.log('PASS',key,cursors.size,'inputs');
}
console.log('PASS',checks,'one-input traces',direct?'against MPFR streams':'against separate rational intervals');
if(exhaustive) console.log('PASS complete',RP.N*(only?4:8),'returns checked');
