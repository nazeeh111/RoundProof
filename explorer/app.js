(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const all = selector => document.querySelectorAll(selector);
  const db = JSON.parse($('records').textContent);
  const repo = 'https://github.com/nazeeh111/RoundProof';
  const int = n => n.toLocaleString('en-US');
  const signed = n => (n < 0 ? '−' : n ? '+' : '') + int(Math.abs(n));
  const hex = RP.hex;
  const pages = {inspect:'Rounding inspector',coverage:'Block coverage',speed:'Benchmarks',proof:'Certificate'};
  const domains = {
    target:['log1pmx','expm1mx'], style:['tight','sampled'], mode:['fast','off'], clock:['cpu','wall'],
    measure:['independent','chain','errors','size']
  };
  const samples = {
    log1pmx:{repair:0x380005a4,edge:0x3827b675,fast:0x38000000},
    expm1mx:{repair:0x38000422,edge:0x38206308,fast:0x38000000}
  };
  const names = {control:'Identity control','RP-fast':'Sampled · fused','RP-off':'Sampled · split',
    'tight-fast':'Minimum · fused','tight-off':'Minimum · split','always-quintic':'Always quintic',
    'Apple-f32':'Apple binary32','Apple-f64':'Apple binary64','CORE-f32':'CORE-MATH binary32',
    'atanh-series':'Atanh series'};
  const labels = ['Fallback calls','Cubic errors','Boundary risks','Maximum error','Fast clearance'];
  const defaults = {page:'inspect',target:'log1pmx',style:'tight',mode:'fast',clock:'cpu',measure:'independent',
    bits:0x380005a4,radius:null,block:0,metric:2};
  let state = {...defaults};
  let current, toastTimer, compareTicket = 0;
  const kernel = () => db.kernels[[state.target,state.style,state.mode].join('/')];
  const key = (k, v) => Object.hasOwn(domains,k) && domains[k].includes(v);
  const text = (id,value) => { $(id).textContent=value; };
  const selected = (btn,active) => btn.setAttribute('aria-pressed',String(active));
  const pairs = rows => rows.map(([label,value])=>`<dt>${label}</dt><dd>${value}</dd>`).join('');
  const table = (head,rows) => `<table><thead><tr>${head.map(h=>'<th scope="col">'+h+'</th>').join('')}</tr></thead><tbody>${rows.join('')}</tbody></table>`;
  const row = (cells,cls='') => `<tr class="${cls}">${cells.map(c=>'<td>'+c+'</td>').join('')}</tr>`;
  const urlFor = file => repo+'/blob/main/'+file;

  // Only bounded, typed parameters can enter the display. The hash contains no file paths.
  function restore() {
    const [page, query] = location.hash.substring(1).split('?');
    const values = new URLSearchParams(query);
    state = {...defaults};
    if (Object.hasOwn(pages,page)) state.page = page;
    for (const k of Object.keys(domains)) if (key(k,values.get(k))) state[k]=values.get(k);
    state.bits=samples[state.target].repair;
    let error='';
    if (values.has('x')) {
      try { state.bits=RP.parse(values.get('x')); }
      catch { error='That link had an out-of-range input. Showing the correction example.'; }
    }
    state.block = Math.floor((state.bits - RP.LO) / 2**18);
    if (state.page==='inspect' && values.has('r')) {
      const r=values.get('r');
      if (/^\d{1,4}$/.test(r) && +r<=2047) state.radius=+r;
      else error='Invalid guard radius in link. Showing the archived radius.';
    }
    if (state.page==='coverage') {
      if (/^\d{1,2}$/.test(values.get('block')) && +values.get('block') < 32) state.block=+values.get('block');
      if (/^[0-4]$/.test(values.get('metric'))) state.metric=+values.get('metric');
    }
    render();
    if (error) { text('notice',error); $('notice').hidden=false; }
  }

  function url() {
    const p = new URLSearchParams({target:state.target,style:state.style,mode:state.mode,x:hex(state.bits)});
    if (state.page==='inspect' && state.radius!==null && state.radius!==kernel().graph[2]) p.set('r',state.radius);
    if (state.page==='coverage') {p.set('block',state.block); p.set('metric',state.metric);}
    if (state.page==='speed') {p.set('clock',state.clock);p.set('measure',state.measure);}
    return '#'+state.page+'?'+p.toString();
  }
  function save(push=false) {
    const path=url();
    if(location.hash===path) return;
    try { history[push?'pushState':'replaceState'](null,'',path); }
    catch { location.hash=path; }
  }
  function go(page) {
    state.page=page;
    state.radius=null;
    render();
    save(true);
    window.scrollTo(0,0);
    $('main').focus({preventScroll:true});
  }

  async function copy(value,label) {
    try {
      await navigator.clipboard.writeText(value);
      clearTimeout(toastTimer);
      text('toast',label); $('toast').hidden=false;
      toastTimer=setTimeout(()=>{$('toast').hidden=true;},2200);
    } catch {
      $('copy-text').value=value;
      $('manual').showModal();
      $('copy-text').select();
    }
  }
  function download(file,bytes,mime) {
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([bytes],{type:mime}));
    a.download=file; document.body.append(a); a.click(); a.remove();
    setTimeout(()=>URL.revokeObjectURL(a.href),10000);
  }
  function bodyBytes(k) { return Uint8Array.from(k.body.match(/../g),w=>parseInt(w,16)); }
  function changeBits(bits, sim=null) {
    state.bits=bits; state.radius=sim; state.block=Math.floor((bits-RP.LO)/2**18);
    render(); save();
  }

  // Center the integer bin ruler on the same 16-bit field that the guard tests.
  function ruler(t) {
    const w=Math.max(232,Math.floor($('ruler').getBoundingClientRect().width));
    const small=w<480, pad=small?22:42, h=small?180:188;
    const half=(w-2*pad)/2, mid=w/2;
    const need=Math.max(80,t.r*1.42,Math.abs(t.delta)*1.1);
    const span=[100,200,400,800,1600,3200,6400,12800,25600,32768].find(s=>s>=need)||32768;
    const x=n=>mid+half*n/span;
    const pin=x(t.delta), left=x(-t.r), right=x(t.r);
    const anchor=pin<mid?'start':'end';
    const pos=pin+(anchor==='start'?10:-10);
    const shape = (a,b,c,d,color,width=1) =>
      `<path d="M${a} ${b}L${c} ${d}" stroke="${color}" stroke-width="${width}"/>`;
    const label=(a,b,s,cls='',align='middle') =>
      `<text class="${cls}" x="${a}" y="${b}" text-anchor="${align}">${s}</text>`;
    let drawing=`<defs><pattern id="hatching" width="6" height="6" patternUnits="userSpaceOnUse"><path d="M-1 1L1 -1M0 6L6 0M5 7L7 5" stroke="#946732" stroke-opacity=".38"/></pattern></defs>`;
    // A single bin at r=0 remains visible as one line.
    drawing+=`<rect x="${left}" y="64" width="${right-left}" height="32" fill="var(--band)"/><rect x="${left}" y="64" width="${right-left}" height="32" fill="url(#hatching)"/>`;
    drawing+=shape(pad,80,w-pad,80,'#79797f') + shape(mid,48,mid,112,'#b7b7bc');
    const divisions=small?40:80;
    for(let i=0;i<=divisions;i++){
      const u=x((2*i/divisions-1)*span);
      const length=i%(divisions/4)===0 ? 14 : i%5===0 ? 9 : 4;
      drawing+=shape(u,80-length,u,80+length,'#85858b');
    }
    if (right-left>1) drawing+=shape(left,57,left,102,'var(--accent)') + shape(right,57,right,102,'var(--accent)');
    else drawing+=shape(mid,57,mid,102,'var(--accent)');
    const ticks=(small&&span>=1600)||w<290?[-1,0,1]:[-1,-.5,0,.5,1];
    for(const v of ticks) {
      const delta=Math.min(32767,v*span);
      drawing+=label(x(delta),123,delta===0?'0':signed(delta),'',v===-1?'start':v===1?'end':'middle');
    }
    drawing+=label(mid,142,'Midpoint');
    drawing+=shape(pin,16,pin,106,'var(--accent)',1.5);
    drawing+=`<path d="M${pin} 72l7 8-7 8-7-8Z" fill="var(--accent)" stroke="var(--surface)" stroke-width="2"/>`;
    drawing+=label(pos,24,'Cubic '+signed(t.delta),'active',anchor);
    drawing+=label(pos,42,'Bin '+int(t.bin),'',anchor);
    const range=t.r===0?'0 only':'±'+int(t.r)+' bins';
    drawing+=label(mid,h-6,'Fallback interval  '+range,'label');
    $('ruler').innerHTML=`<svg role="img" aria-label="Cubic bin ${t.bin}, offset ${t.delta} from midpoint. Fallback when within ${t.r} bins." viewBox="0 0 ${w} ${h}">${drawing}</svg>`;
  }
  function inspector() {
    const k=kernel();
    const t=RP.trace(k,state.bits,state.radius);
    current=t;
    $('bits').value=hex(t.bits);
    $('bits').setAttribute('aria-invalid','false');
    $('invalid').hidden=true;
    document.querySelector('.apply').hidden=true;
    $('prev').disabled=t.bits===RP.LO;
    $('next').disabled=t.bits===RP.END-1;
    text('formula',k.target==='log1pmx'?'log(1 + x) − x':'exp(x) − 1 − x');
    for(const b of all('[data-case]')) {
      selected(b,samples[k.target][b.dataset.case]===t.bits && (state.style==='tight'||b.dataset.case!=='edge'));
      b.title=b.dataset.case==='edge'?'Show the minimum-radius witness':hex(samples[k.target][b.dataset.case]);
    }
    ruler(t);
    $('range').value=t.r; $('radius').value=t.r; $('reset').hidden=!t.simulated;
    text('challenge',t.simulated?'Restore archived radius':t.fallback&&t.delta!==0?'Try skipping this fallback':'Reduce the radius by one');
    $('kind').className='subtle'+(t.simulated?' sim':'');
    text('kind',t.simulated?'Simulation':'RP1 · Single input');
    text('return',hex(t.result));
    const sequence=t.result.toString(2).padStart(32,'0');
    const mask=(t.cubic^t.result)>>>0;
    $('bitstrip').innerHTML=sequence.match(/.{4}/g).map((n,j)=>'<span>'+[...n].map((digit,i)=>
      `<i class="${digit==='1'?'one':''} ${(mask>>>(31-4*j-i))&1?'change':''}"></i>`).join('')+'</span>').join('');
    $('bitstrip').setAttribute('role','img');
    $('bitstrip').setAttribute('aria-label','Result in binary '+sequence+'. Amber marks bits that differ from the cubic.');
    const corrected=t.target!==t.cubic;
    const verdict=t.mismatch?'Incorrect rounding':t.riskMiss?'Unguarded risk':t.fallback?'Quintic fallback':'Cubic fast path';
    text('verdict',verdict);
    text('quick-verdict',verdict);
    text('quick-kind',t.simulated?'Simulation':'Return value');
    text('quick-return',hex(t.result));
    $('quick').classList.toggle('bad',t.mismatch||t.riskMiss);
    $('verdict').classList.toggle('bad',t.mismatch||t.riskMiss);
    const explanation=t.mismatch&&t.fallback?'The simulated longer path misses the rational reference. Reset to the compiled guard.':
      t.mismatch?'The simulated guard skips the repair. The return misses the reference by one ULP.':
      t.riskMiss?'The return matches here, but the error bound reaches the midpoint. RP1 requires a fallback.':
      t.fallback?(corrected?'Two more terms correct the cubic by one ULP. Amber marks the changed bits.':
        'The guard takes the longer path. The cubic already rounds to the reference here.'):
        'The cubic clears the rounding boundary and matches the reference without a fallback.';
    text('detail',explanation);
    $('compare').innerHTML=pairs([['Cubic alone',hex(t.cubic)],['Rational reference',hex(t.target)],
      ['Boundary risk',t.risk?'Yes':'No'],['Return error',int(Math.abs(t.target-t.result))+' ULP']]);
    const total=col=>k.blocks.reduce((s,r)=>s+r[col],0);
    const stats=[['Inputs checked',RP.N],['Cubic errors',total(1)],['Fallback calls',total(0),(total(0)/RP.N*100).toFixed(4)+'%'],['Final errors',0]];
    $('summary').innerHTML=stats.map(([name,value,note])=>`<div class="stat"><span>${name}</span><strong>${int(value)}${note?'<small>'+note+'</small>':''}</strong></div>`).join('');
    document.querySelector('.overview h2').textContent=t.simulated?'Archived replay · radius '+t.radius:'Full-domain replay';
    $('math').innerHTML=pairs([['Input value',t.input.toExponential(10)],['Guard field · bits 13–28',t.bin.toString(2).padStart(16,'0')],
      ['Inclusive interval',int(32768-t.r)+' – '+int(32768+t.r)],['Distance to midpoint',int(t.distance)+' binary64 ulps'],
      ['Error bound, rounded up',int(t.error)+' binary64 ulps'],['Proof block',t.block+1+' of 32'],
      ['Compiled radius',int(t.radius)+' bins'],['Body size',k.body.length/2+' bytes']]);
  }

  function drawCoverage() {
    const k=kernel(), f=state.metric, chosen=state.block;
    $('metric').value=f;
    $('block-table').dataset.col=String(f+3);
    const w=Math.floor($('chart').getBoundingClientRect().width), h=230, left=w<640?50:54, top=14, base=h-32;
    const unit=(w-left-8)/32;
    const values=k.blocks.map(row=>row[f]), peak=Math.max(...values);
    const scale=Math.pow(10,Math.floor(Math.log10(peak/4)));
    const ceiling=Math.ceil(peak/4/scale)*4*scale;
    const y=v=>base-v/ceiling*(base-top);
    const compact=n=>n>=1e6?(n/1e6)+'M':n>=1e3?n/1e3+'k':int(n);
    let svg='';
    for(let i=0;i<=4;i++) {
      const z=ceiling*i/4;
      svg+=`<line x1="${left}" x2="${w-8}" y1="${y(z)}" y2="${y(z)}" stroke="var(--line)"/><text x="${left-10}" y="${y(z)+4}" text-anchor="end">${compact(z)}</text>`;
    }
    values.forEach((v,i)=>{
      const start=left+i*unit;
      svg+=`<rect x="${start+1}" y="${y(v)}" width="${Math.max(1,unit-2)}" height="${base-y(v)}" fill="${i===chosen?'var(--accent)':'#79797f'}"/>`;
      if((i+1)%(w<600?8:4)===0)svg+=`<text x="${start+unit/2}" y="${base+20}" text-anchor="middle">${i+1}</text>`;
    });
    $('chart').innerHTML=`<svg role="img" aria-label="${labels[f]} for each block in input order" viewBox="0 0 ${w} ${h}">${svg}</svg><div class="hits" style="left:${left}px" role="group" aria-label="Select a block with Left and Right">${values.map((v,i)=>`<button tabindex="${i===chosen?0:-1}" aria-label="Block ${i+1}, ${int(v)} ${labels[f]}" aria-pressed="${chosen===i}" title="Block ${i+1} · ${int(v)}" data-block="${i}"></button>`).join('')}</div>`;
    const start=RP.LO+chosen*2**18;
    $('block-info').innerHTML=`<strong>Block ${chosen+1}</strong><span class="mono">${hex(start)} – ${hex(start+2**18-1)}</span><span>${int(values[chosen])} ${f>=3?'binary64 ulps':labels[f].toLowerCase()}</span><button class="link" id="find-case">Trace a correction →</button>`;
    if (k.blocks[chosen][1]===0) $('find-case').textContent='Trace first input →';
    $('block-table').innerHTML=table(['Block','First input','Fallbacks','Cubic errors','Risks','Max error¹','Clearance¹'],
      k.blocks.map((v,i)=>row([`<button data-block="${i}" class="link" aria-label="Select block ${i+1}">${i+1}</button>`,hex(RP.LO+i*2**18),...v.map(int)],chosen===i?'current':'')))+
      '<p class="subtle">¹ In binary64 ulps. Maximum error rounds up and minimum fast clearance rounds down.</p>';
  }

  function benchmark() {
    const cpu=state.clock==='cpu';
    $('bench-table').dataset.col=String(domains.measure.indexOf(state.measure)+2);
    const group=db.bench.filter(r=>r.target===state.target);
    const value=r=>+r[cpu?'cpu_independent':'ns_independent'];
    const max=Math.max(...group.map(value));
    text('bench-intro',(cpu?'Thread CPU time excludes descheduled time.':'Wall time includes heavy host contention.')+' Apple M4, seven trials of 2,097,152 indirect calls each. Medians are in nanoseconds.');
    $('bench-table').innerHTML=table(['Method','Independent (ns)','Chain (ns)','Errors','Body (B)'],
      group.map(r=>row([names[r.method],`<div class="bar"><b><i class="${r.method.startsWith('tight-')?'focus':''}" style="width:${value(r)/max*100}%"></i></b><span>${value(r).toFixed(3)}</span></div>`,
        r[cpu?'cpu_chain':'ns_chain'], r.method==='control'?'—':int(+r.errors), +r.certified_bytes||'—'])));
    text('bench-note','The library rows subtract x after the call. Errors belong to that composition. The identity control measures harness cost. Body sizes apply only to certified kernels. Results are from the run with pre- and post-run hashes.');
    const stages={'cold-fast':'Cold fused','cold-off':'Cold split','changed-off':'Split after fused','same-off':'Same split graph','full-off':'Full regeneration'};
    $('cost-table').innerHTML=table(['Stage','Wall time (s)','Reused centers','Reused blocks'],
      Object.keys(stages).map(key=>{
        const a=db.cost.filter(r=>r.target===state.target && r.stage===key).sort((x,y)=>x.wall_seconds-y.wall_seconds);
        const m=a[2];
        const kept=int(+m.centers_reused)+' centers · '+m.blocks_reused+' blocks';
        return row([stages[key]+'<small class="kept">Reused '+kept+'</small>',(+m.wall_seconds).toFixed(6),int(+m.centers_reused),m.blocks_reused+' / 32']);
      }));
  }

  function certificate() {
    const k=kernel(), n=k.body.length/2;
    text('filename',k.base.split('/').pop()+'.json');
    $('proof-details').innerHTML=pairs([['Format','RP1 · A64-LE-RN'],['Covered inputs',int(RP.N)],
      ['Guard radius',k.graph[2]+' bins'],['Fused sites',k.graph[1]===15?'4 / 4':'0 / 4'],['Entry extent',n+' bytes']]);
    text('digest',k.sha);
    text('cmd','make -B work/replay\npython3 check.py '+k.target+' '+k.base+'.bin '+k.base+'.json');
    const t=RP.trace(k,state.bits), words=k.body.match(/.{8}/g);
    const exit=words.length-2, guard=k.guard;
    const count=t.fallback?words.length:guard+8;
    text('route',`At ${hex(t.bits)}, the compiled guard ${t.fallback?'selects the quintic':'branches directly to the return'}. The model visits ${count} of ${words.length} instructions.`);
    const parts=[['Cubic',0,guard],['Guard',guard,guard+6],['Quintic',guard+6,exit],['Return · .Lresult',exit,words.length]];
    $('words').innerHTML=parts.map(([title,first,end])=>{
      const skipped=first===guard+6&&!t.fallback;
      const block=words.slice(first,end).map((w,j)=>{
        const i=first+j, hexWord=w.match(/../g).reverse().join('');
        return `<li><small>+${(4*i).toString(16).padStart(3,'0')}</small><code>${hexWord}</code><code>${k.asm[i]}</code></li>`;
      }).join('');
      return `<section class="${first===guard?'guard':skipped?'skipped':''}"><h3>${title}<small>${skipped?'Skipped':(end-first)+' reached'}</small></h3><ol>${block}</ol></section>`;
    }).join('');
    ++compareTicket;
    $('file').value='';
    text('match','No file selected'); $('match').className='';
  }

  async function compareFile(file) {
    if (!file) return;
    const ticket=++compareTicket, bytes=bodyBytes(kernel());
    text('match','Reading entry bytes…'); $('match').className='';
    let message, status='bad';
    try {
      if(file.size!==bytes.length) message='Length mismatch. Expected '+bytes.length+' bytes, received '+int(file.size)+'.';
      else {
        const data=new Uint8Array(await file.arrayBuffer());
        const diff=bytes.findIndex((x,i)=>x!==data[i]);
        if(diff===-1){message='Exact byte match · '+bytes.length+' bytes';status='ok';}
        else message='Mismatch at byte offset 0x'+diff.toString(16)+'. This record cannot bind that body.';
      }
    } catch { message='Could not read the file. Select it again.'; }
    if(ticket===compareTicket){text('match',message);$('match').className=status;}
  }

  function render() {
    $('notice').hidden=true;
    document.title=pages[state.page]+' · RoundProof';
    text('title',pages[state.page]);
    for (const b of all('#rail button')) {
      if (b.dataset.page===state.page) b.setAttribute('aria-current','page');
      else b.removeAttribute('aria-current');
    }
    for (const el of all('.view')) el.hidden=el.id!==state.page;
    for (const b of all('[data-key]')) selected(b,state[b.dataset.key]===b.dataset.value);
    $('clocks').hidden=state.page!=='speed';
    $('design').hidden=$('arithmetic').hidden=state.page==='speed';
    const back=state.page==='proof'||state.page==='speed';
    text('primary',back?'Trace input':'View certificate');
    $('primary').dataset.page=back?'inspect':'proof';
    try {
      ({inspect:inspector,coverage:drawCoverage,speed:benchmark,proof:certificate})[state.page]();
    } catch (err) {
      $(state.page).hidden=true;
      text('notice','Cannot display this record. '+err.message);
      $('notice').hidden=false;
    }
  }

  function submit() {
    try { changeBits(RP.parse($('bits').value),state.radius); }
    catch(err) {
      $('bits').setAttribute('aria-invalid','true');
      text('invalid',err.message+' Last trace: '+hex(state.bits)+'.'); $('invalid').hidden=false;
    }
  }
  document.querySelector('.skip').onclick=e=>{e.preventDefault();$('main').focus();};
  $('entry').onsubmit=e=>{e.preventDefault();submit();};
  $('bits').oninput=()=>{document.querySelector('.apply').hidden=false; $('invalid').hidden=true;};
  $('bits').onkeydown=e=>{if(e.key==='Escape')inspector();};
  const setRadius=r=>{
    state.radius= r===kernel().graph[2] ? null:r;
    inspector();save();
  };
  $('range').oninput=e=>setRadius(Number(e.target.value));
  $('radius').onchange=e=>{
    const r=e.target.valueAsNumber;
    if(!Number.isInteger(r)||r<0||r>2047){
      e.target.value=current.r; text('invalid','Radius must be an integer from 0 through 2,047.'); $('invalid').hidden=false;
    }else setRadius(r);
  };
  $('reset').onclick=()=>setRadius(kernel().graph[2]);
  $('challenge').onclick=()=>setRadius(current.simulated?current.radius:Math.min(current.radius,Math.abs(current.delta)||current.radius)-1);
  $('quick').onclick=()=>{$('result').focus({preventScroll:true});$('result').scrollIntoView({block:'center'});};
  $('chart').onkeydown=e=>{
    if(!e.target.matches('.hits button'))return;
    const i=state.block, j={ArrowLeft:Math.max(0,i-1),ArrowRight:Math.min(31,i+1),Home:0,End:31}[e.key];
    if(Number.isInteger(j)){e.preventDefault();document.querySelector(`.hits [data-block="${j}"]`).click();}
  };
  $('prev').onclick=()=>changeBits(state.bits-1,state.radius);
  $('next').onclick=()=>changeBits(state.bits+1,state.radius);
  $('metric').onchange=e=>{state.metric=+e.target.value;drawCoverage();save();};
  $('share').onclick=()=>copy((location.protocol==='file:'?'https://nazeeh111.github.io/RoundProof/':location.href.split('#')[0])+url(),'Case link copied');
  $('copy-sha').onclick=()=>copy(kernel().sha,'Digest copied');
  $('copy-cmd').onclick=()=>copy($('cmd').textContent,'Command copied');
  $('file').onchange=e=>compareFile(e.target.files[0]);
  $('json').onclick=()=>download(kernel().base.split('/').pop()+'.json',kernel().record,'application/json');
  $('download-bin').onclick=()=>download(kernel().base.split('/').pop()+'.bin',bodyBytes(kernel()),'application/octet-stream');
  $('close').onclick=()=>$('guide').close();
  $('paper').href=urlFor('output/pdf/kernel-certificates.pdf');
  for(const a of all('a[data-file]')) {a.href=urlFor(a.dataset.file);a.target='_blank';a.rel='noopener';}
  document.addEventListener('click',e=>{
    const b=e.target.closest('button,a[data-page]'); if(!b)return;
    const {page,key:k,value,case:example,block}=b.dataset;
    if (page){e.preventDefault();go(page);}
    else if(b.hasAttribute('data-help')) $('guide').showModal();
    else if (k&&key(k,value)) {
      const preset=Object.keys(samples[state.target]).find(p=>samples[state.target][p]===state.bits);
      state[k]=value; state.radius=null;
      if(k==='target' && preset){state.bits=samples[state.target][preset]; if(state.page!=='coverage')state.block=Math.floor((state.bits-RP.LO)/2**18);}
      render();save();
    } else if(example) {
      if(example==='edge') state.style='tight';
      changeBits(samples[state.target][example]);
    } else if(block!==undefined) {
      const chart=b.closest('.hits');
      state.block=+block;drawCoverage();save();
      const btn=document.querySelector((chart?'.hits':'#block-table')+' button[data-block="'+state.block+'"]');
      btn.focus({preventScroll:true});
      if(!chart) $('chart').scrollIntoView({block:'center'});
    } else if(b.id==='find-case') {
      const first=RP.LO+state.block*2**18;
      let bits=first;
      if(kernel().blocks[state.block][1]) {
        for(;bits<first+2**18;bits++) {
          const t=RP.trace(kernel(),bits);
          if(t.cubic!==t.target)break;
        }
      }
      if(bits<first+2**18){state.bits=bits;go('inspect');}
    }
  });
  window.addEventListener('hashchange',restore);
  window.addEventListener('resize',()=>{
    if(state.page==='inspect'&&current)ruler(current);
    if(state.page==='coverage'){
      const focus=document.activeElement?.closest('.hits,#block-table');
      drawCoverage();
      if(focus)document.querySelector(`${focus.id?'#block-table':'.hits'} [data-block="${state.block}"]`)?.focus({preventScroll:true});
    }
  });
  restore();
})();
