(() => {
'use strict';
const get=id=>document.getElementById(id);
const COLORS=ACO_DISPLAY.colors;
const METRICS={connected_coverage:['Connected coverage',true],delivery_per_potential:['Delivered / potential',true],energy_mj:['Total energy (mJ model)',false],energy_per_delivery_mj:['Energy per delivered packet (mJ model)',false],active_sensors:['Active sensing nodes',false]};
let state=null;
let requestSequence=0;
const fmt=(n,d=2)=>Number(n).toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:d});
function value(n,m){return METRICS[m][1]?fmt(n*100)+'%':fmt(n,m==='active_sensors'?1:3)}
function color(key){return COLORS[key]||'#64748b'}
function barChart(data,metric){
 const vals=data.algorithms.map(a=>a.means[metric]);const max=Math.max(1e-10,...vals);
 return data.algorithms.map(a=>{
   const name=ACO_DISPLAY.names[a.key]||a.name;
   return `<div class="research-benchmark-bar"><span>${name}</span><div class="research-bar-track"><i style="width:${100*a.means[metric]/max}%;background:${color(a.key)}"></i></div><b>${value(a.means[metric],metric)}</b></div>`;
 }).join('');
}
function lineChart(rows,metric,colorHex){
 const w=535,h=93,L=14,R=15,T=12,B=18;const vs=rows.map(r=>r[metric]);
                                                                               
 const max=window.__sharedMax||1;
 const X=i=>L+(w-L-R)*i/Math.max(1,rows.length-1),Y=v=>T+(h-T-B)*(1-v/max);
 let s=`<svg role="img" aria-label="Data by seed" viewBox="0 0 ${w} ${h}"><line x1="${L}" x2="${w-R}" y1="${h-B}" y2="${h-B}" stroke="#d4deeb"/>`;
 s+=`<polyline points="${vs.map((v,i)=>`${X(i)},${Y(v)}`).join(' ')}" stroke="${colorHex}" stroke-width="2.7" fill="none"/>`;
 vs.forEach((v,i)=>{if(rows.length<=32||i%3===0)s+=`<circle cx="${X(i)}" cy="${Y(v)}" r="2.4" fill="${colorHex}"><title>Seed ${rows[i].seed}: ${value(v,metric)}</title></circle>`;});
 return s+`<text x="${L}" y="${h-3}" font-size="10" fill="#8292a8">${rows[0].seed}</text><text x="${w-R}" y="${h-3}" text-anchor="end" font-size="10" fill="#8292a8">${rows[rows.length-1].seed}</text></svg>`;
}
function draw(data){state=data;const m=get('cmp-metric').value;
 get('cmp-summary').innerHTML=`<table><thead><tr><th>Algorithm</th><th>Number of seeds</th><th>Connected coverage</th><th>Delivered / potential demand</th><th>Energy (mJ)</th><th>Active sensors</th></tr></thead><tbody>${data.algorithms.map(a=>`<tr><td>${a.name}</td><td>${a.seeds}</td><td>${value(a.means.connected_coverage,'connected_coverage')}</td><td>${value(a.means.delivery_per_potential,'delivery_per_potential')}</td><td>${value(a.means.energy_mj,'energy_mj')}</td><td>${value(a.means.active_sensors,'active_sensors')}</td></tr>`).join('')}</tbody></table>`;
 get('cmp-bar-chart').innerHTML=barChart(data,m);
 window.__sharedMax=Math.max(1e-10,...data.algorithms.flatMap(a=>a.series.map(s=>s[m])))*1.08;
 get('cmp-seed-chart').innerHTML=data.algorithms.map(a=>`<div class="research-micro-plot"><strong style="color:${color(a.key)}">${a.name}</strong>${lineChart(a.series,m,color(a.key))}</div>`).join('');
 delete window.__sharedMax;
 get('cmp-dynamic-note').textContent=`Viewing: ${data.split} / ${data.scenario} / ${data.motes} sensor / ${data.seed_count} seeds. All charts share the same Y-axis starting at zero and seed domain; overlapping curves are separated into panels without changing data. Source: ${data.source}.`;
 get('cmp-export').disabled=false;
}
async function load(){const seq=++requestSequence;state=null;get('cmp-export').disabled=true;get('cmp-status').textContent='Reading locked results…';
 const p=new URLSearchParams({split:get('cmp-split').value,scenario:get('cmp-scenario').value,motes:get('cmp-motes').value});
 try{const res=await fetch('/api/research/three?'+p,{cache:'no-store'}),v=await res.json();if(seq!==requestSequence)return;if(!res.ok)throw Error(v.error||'Data load error');draw(v);get('cmp-status').textContent=`Downloaded ${v.seed_count*3} matched rows from original CSV (3 algorithms × ${v.seed_count} seed).`;}
 catch(e){if(seq!==requestSequence)return;get('cmp-summary').replaceChildren();get('cmp-bar-chart').replaceChildren();get('cmp-seed-chart').replaceChildren();get('cmp-dynamic-note').textContent='';get('cmp-status').textContent='Error: '+e.message;}}
['cmp-split','cmp-scenario','cmp-motes'].forEach(id=>get(id).addEventListener('change',load));
get('cmp-metric').addEventListener('change',()=>state&&draw(state));
get('cmp-export').addEventListener('click',()=>{
 if(!state)return;const head=['split','scenario','motes','seed','algorithm_key','algorithm',...Object.keys(state.algorithms[0].means)];const records=[];
 for(const a of state.algorithms)for(const s of a.series)records.push([state.split,state.scenario,state.motes,s.seed,a.key,a.name,...head.slice(6).map(k=>s[k])]);
 const quote=s=>'"'+String(s).replace(/"/g,'""')+'"';const csv='\ufeff'+[head,...records].map(row=>row.map(quote).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8;'})),link=document.createElement('a');link.href=url;link.download=`intel_${state.split}_${state.scenario}_${state.motes}_three_aco.csv`;document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
load();
})();

                                                                               
(() => {
'use strict';
const g=id=>document.getElementById(id);
const fmt=n=>Number(n).toLocaleString('en-US',{maximumFractionDigits:3});
g('live3-legacy').addEventListener('change',()=>{for(const id of ['live3-greedy','live3-hc']){g(id).disabled=g('live3-legacy').checked;if(g(id).disabled)g(id).checked=false;}});
g('live3-run').addEventListener('click',async()=>{
 const seed=Number(g('live3-seed').value),count=Number(g('live3-count').value),pdr=Number(g('live3-pdr').value),radius=Number(g('live3-radius').value),hc=g('live3-hc').checked?'1':'0';
 if(!g('live3-seed').value.trim()||!Number.isInteger(seed)||seed<0||seed>999999){g('live3-status').textContent='Invalid seed.';return;}
 const button=g('live3-run');button.disabled=g('live3-factorial').disabled=true;g('live3-status').textContent='Running three ACO strategies with matching seed and PDR…';
 try{
  const greedy=g('live3-legacy').checked?'legacy':(g('live3-greedy').checked?'1':'0');const q=new URLSearchParams({seed,count,pdr,radius,hc,greedy}),r=await fetch('/api/research/live_three?'+q,{cache:'no-store'}),v=await r.json();
  if(!r.ok)throw Error(v.error||'Unable to run');
  g('live3-table').innerHTML=`<table><thead><tr><th>Algorithm</th><th>Connected coverage</th><th>Delivered / potential demand</th><th>Modeled energy (mJ)</th><th>Sensing sources</th><th>Delivered packets</th></tr></thead><tbody>${v.algorithms.map(a=>`<tr><td style="color:${ACO_DISPLAY.colors[a.key]}">${ACO_DISPLAY.names[a.key]}</td><td>${fmt(100*a.connected_coverage)}%</td><td>${fmt(100*a.delivery_per_potential)}%</td><td>${fmt(a.energy_mj)}</td><td>${a.active_sensors}</td><td>${a.delivered_packets}</td></tr>`).join('')}</tbody></table>`;
  g('live3-factorial-results').hidden=true;g('live3-results').hidden=false;g('live3-results').querySelector('h3').textContent=`Latest run · ${v.experiment_mode} · seed ${v.seed} · ${v.motes} motes · 24 rounds`;g('live3-status').textContent=`Complete · ${v.experiment_mode}: seed ${v.seed}, ${v.motes} sensor, ${v.rounds} rounds; locked results are unchanged.`;
 }catch(e){g('live3-status').textContent='Error: '+e.message+(!g('live3-results').hidden||!g('live3-factorial-results').hidden?' · Previous results remain unchanged.':'');}finally{button.disabled=g('live3-factorial').disabled=false;}
});

g('live3-factorial').addEventListener('click',async()=>{
 const run=g('live3-run'),btn=g('live3-factorial');run.disabled=btn.disabled=true;
 const q=new URLSearchParams({seed:g('live3-seed').value,seeds:'1',count:g('live3-count').value,pdr:g('live3-pdr').value,radius:g('live3-radius').value,rounds:'24'});
 g('live3-status').textContent='Running all 12 configurations with the same seed…';
 try{
  const response=await fetch('/api/intel/factorial?'+q,{cache:'no-store'}),v=await response.json();if(!response.ok)throw Error(v.error||'Run failed');
  if(!Array.isArray(v.rows)||v.rows.length!==12||v.seeds!==1||v.count!==Number(q.get('count'))||v.rounds!==24||v.pdr!==Number(q.get('pdr'))||v.radius!==Number(q.get('radius')))throw Error('Invalid experiment response');
  const seen=new Set();for(const r of v.rows){
   const key=r.key+'|'+r.mode;
   if(seen.has(key)||r.seed!==Number(q.get('seed'))||!Object.hasOwn(ACO_DISPLAY.names,r.key)||typeof r.greedy!=='boolean'||typeof r.hill_climbing!=='boolean'||r.mode!==('ACO'+(r.greedy?' + Greedy':'')+(r.hill_climbing?' + Hill Climbing':''))||!['mean_connected_coverage','mean_delivery_over_potential','total_energy_mj_model','sensing_nodes'].every(k=>typeof r[k]==='number'&&Number.isFinite(r[k])&&r[k]>=0)||r.mean_connected_coverage>1||r.mean_delivery_over_potential>1)throw Error('Invalid experiment response');
   seen.add(key);
  }
  const groups=new Map(v.rows.map(r=>[r.key+'|'+r.mode,r]));
  const rows=Object.keys(ACO_DISPLAY.names).flatMap(key=>['ACO','ACO + Greedy','ACO + Hill Climbing','ACO + Greedy + Hill Climbing'].map(mode=>{
   const r=groups.get(key+'|'+mode),base=groups.get(key+'|ACO');if(!r||!base)throw Error('Missing comparator configuration');
   return `<tr><td style="color:${ACO_DISPLAY.colors[key]}">${ACO_DISPLAY.names[key]}</td><td>${mode}</td><td>${fmt(100*r.mean_connected_coverage)}%</td><td>${fmt(100*r.mean_delivery_over_potential)}%</td><td>${fmt(r.total_energy_mj_model)}</td><td>${base.total_energy_mj_model>0?fmt(100*(1-r.total_energy_mj_model/base.total_energy_mj_model))+'%':'—'}</td><td>${r.sensing_nodes}</td></tr>`;
  }));
  g('live3-factorial-results').innerHTML=`<h3>12-configuration comparison · seed ${Number(q.get('seed'))} · ${v.count} mote · PDR ${v.pdr} · radius ${v.radius} m</h3><p>Compared with the ACO-only baseline of each family; excluded from locked validation.</p><table><thead><tr><th>Algorithm</th><th>Mode</th><th>Connected coverage</th><th>Delivered / potential demand</th><th>Energy (mJ)</th><th>Saving</th><th>Source</th></tr></thead><tbody>${rows.join('')}</tbody></table>`;
  g('live3-results').hidden=true;g('live3-factorial-results').hidden=false;g('live3-status').textContent='All 12 configurations completed on the same seed.';
 }catch(e){g('live3-status').textContent='Error: '+e.message+' · Previous results remain unchanged.';}finally{run.disabled=btn.disabled=false;}
});
})();
