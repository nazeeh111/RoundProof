// The cover is a rendering of the same rounding decision as the interactive view.
'use strict';
const fs = require('node:fs');
const assert = require('node:assert/strict');
const RP = require('./arithmetic.js');
const html=fs.readFileSync('docs/index.html','utf8');
const data=JSON.parse(html.split('<script type="application/json" id="records">')[1].split('</script>')[0]);
const k=data.kernels['log1pmx/tight/fast'];
const t=RP.trace(k,0x380005a4);
assert.ok(t.fallback && t.cubic !== t.result && t.result === t.target);
const grid='#55555b', paper='#f8f8f7', quiet='#babac0', amber='#f5b45c';
function image(share) {
  const h=share?640:384;
  const fragments=[`<svg viewBox="0 0 1280 ${h}" width="1280" height="${h}" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="title description">
<title id="title">RoundProof — a one-ULP correction</title>
<desc id="description">For log1pmx at ${RP.hex(t.bits)}, the cubic is ${t.delta} bins past the midpoint. The fallback returns ${RP.hex(t.result)}.</desc>
<defs>
  <pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse"><path d="M-1 1L1 -1M0 9L9 0M8 10L10 8" stroke="#745631" stroke-width="1"/></pattern>
</defs>
<rect width="1280" height="${h}" rx="${share?0:16}" fill="#151517"/>`];
  const add=s=>fragments.push(s);
  function text(x,y,s,size=22,color=paper,align='start',mono=false,weight=400){
    const font=mono?'Menlo,Consolas,monospace':'Arial,Helvetica,sans-serif';
    add(`<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="${align}" font-family="${font}">${s}</text>`);
  }
  function line(x1,y1,x2,y2,stroke=grid,w=1) {
    add(`<path d="M${x1} ${y1}L${x2} ${y2}" stroke="${stroke}" stroke-width="${w}"/>`);
  }
  if(share){
    add(`<g stroke="${amber}" stroke-width="2.6" fill="none" stroke-linecap="round" transform="translate(58 54) scale(1.35)">
      <path d="M13 4a15 15 0 0 0 0 28M23 4a15 15 0 0 1 0 28M3 18h8m14 0h8M18 2v6m0 20v6"/>
      <path d="m18 10 6 8-6 8-6-8Z" fill="${amber}" stroke="none"/></g>`);
    text(125,94,'RoundProof',42,paper,'start',false,600);
    text(1220,90,'AArch64   /   binary32',24,quiet,'end',true);
    line(60,141,1220,141,'#37373d');
    add('<g transform="translate(0 154)">');
  }
  text(60,76,'log1pmx',26,paper,'start',true);
  text(202,76,'/',23,grid);
  text(231,76,RP.hex(t.bits),24,quiet,'start',true);
  text(60,149,'Cubic',22,quiet);
  text(60,199,RP.hex(t.cubic),40,paper,'start',true);
  text(60,267,'After fallback',22,quiet);
  text(60,319,RP.hex(t.result),40,amber,'start',true);
  const allBits=t.result.toString(2).padStart(32,'0');
  for(let j=0;j<32;j++){
    const color=((t.cubic^t.result)>>>(31-j))&1 ? amber : allBits[j]==='1'?paper:'#434348';
    const x=338+j*4+Math.floor(j/4)*4;
    add(`<rect x="${x}" y="292" width="3" height="26" fill="${color}"/>`);
  }
  line(548,58,548,326,'#38383c');
  const mid=917, y=193, zoom=.75, loc=v=>mid+v*zoom;
  const x=loc(t.delta);
  for(const fill of ['#32271c','url(#hatch)']) add(`<rect x="${loc(-t.r)}" y="150" width="${2*t.r*zoom}" height="86" fill="${fill}"/>`);
  line(loc(-400),y,loc(400),y,'#c6c4c0');
  for(let b=-400;b<=400;b+=8){
    const ht=b%200===0?24:b%40===0?15:7;
    line(loc(b),y-ht,loc(b),y+ht,b%40===0?'#b9b8b7':'#737274',b%40===0?2:1);
  }
  for (const b of [-t.r,t.r]) line(loc(b),136,loc(b),247,amber,2);
  line(mid,120,mid,251,'#b9b8b7',1);
  line(x,76,x,229,amber,2);
  add(`<path d="M${x} 178l12 15-12 15-12-15Z" fill="${amber}" stroke="#151517" stroke-width="3"/>`);
  text(x+16,85,'Cubic +'+t.delta+' bins',24,amber,'start',false,600);
  text(loc(-t.r),280,'−'+t.r,23,quiet,'middle',true);
  text(mid,280,'0',23,paper,'middle',true);
  text(loc(t.r),280,'+'+t.r,23,quiet,'middle',true);
  text(mid,317,'Rounding midpoint',21,quiet,'middle');
  if(share) {
    add('</g>');
    line(60,544,1220,544,'#37373d');
    text(60,602,'Correct-rounding certificates for compiled numerical kernels',30);
  }
  add('</svg>');
  return fragments.join('\n')+'\n';
}
for(const [file,share] of [['docs/cover.svg',false],['docs/preview.svg',true]]){
  const value=image(share);
  if(process.argv.includes('--check'))assert.equal(fs.readFileSync(file,'utf8'),value);
  else fs.writeFileSync(file,value);
}
