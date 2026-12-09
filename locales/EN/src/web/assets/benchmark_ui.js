                                                       
                                                                              
                                                                           
   
'use strict';
const $ = (id) => document.getElementById(id);
const ARMS = ['v69','v105','v113'];
const LABEL = Object.fromEntries(ARMS.map(k=>[k,ACO_DISPLAY.names[ACO_DISPLAY.syntheticKeys[k]]]));
const ALGORITHM_DESC = {
  v69:'Reactive ACO with battery-risk screening',
  v105:'ACO with energy reserves, QoS and coverage',
  v113:'ACO with relay reserves and controlled standby'
};
const CSV_NAMES = {v69:'reactive_aco', v105:'causal_reserve_joint_aco', v113:'causal_efficiency_aco'};
const COLORS = Object.fromEntries(ARMS.map(k=>[k,ACO_DISPLAY.colors[ACO_DISPLAY.syntheticKeys[k]]]));
const BENCHMARK_METRICS = [
  ['post_delivered','Post-fault delivered packets',1],
  ['post_energy_mj','Post-fault total energy (mJ)',3],
  ['post_mj_packet','Energy per delivered packet (mJ/packet)',6],
  ['post_service_rounds_75','Rounds with delivery ≥ 75%',2],
  ['mean_post_connected_coverage','Mean connected coverage',5],
  ['post_joint_service_coverage_75','Joint service and coverage rounds',2]
];
const TRIAL_METRICS = [
  ['delivered','Delivered packets per round',0],
  ['attempted','Offered packets per round',0],
  ['delivery_ratio','Packet delivery ratio per round',3],
  ['energy_mj','Energy per round (mJ)',4],
  ['cumulative_energy','Cumulative energy (mJ)',3],
  ['connected_coverage','Connected coverage',4],
  ['sensing_coverage','Sensing coverage',4],
  ['alive','Live sensors (nodes)',0],
  ['route_changes_vs_v69','Parents different from reference (nodes)',0],
  ['withheld_packets','Packets suppressed by standby',0]
];
let benchmarks = null;
let latestTrial = null;
function syntheticIdentity(){
 const current=['seed','side','regime','traffic','fault','synthetic-greedy','synthetic-hc'].map(id=>$(id).value);
 const row=latestTrial?.runs?.v69;
 if(row){const vals=[String(row.seed),String(row.side),row.load_regime,row.traffic,row.fault_mode,latestTrial.greedy?'1':'0',latestTrial.hill_climbing?'1':'0'];const node=$('synthetic-run-identity');node.hidden=false;node.textContent='Latest successful run'+' · Seed '+row.seed+' · '+row.side+'×'+row.side+' · '+row.load_regime+' · '+row.traffic+' · '+row.fault_mode+' · Greedy '+(latestTrial.greedy?'ON':'OFF')+' · HC '+(latestTrial.hill_climbing?'ON':'OFF')+(current.some((v,i)=>v!==vals[i])?' · '+'Inputs changed — previous result':'');}
 if(factorialCSVRows?.length){const r=factorialCSVRows[0],vals=[String(r.seed),String(r.side),r.load_regime,r.traffic,r.fault_mode],node=$('synthetic-factorial-identity');node.hidden=$('synthetic-factorial-results').hidden;node.textContent='Latest successful run'+' · 12 · Seed '+r.seed+' · '+r.side+'×'+r.side+' · '+r.load_regime+' · '+r.traffic+' · '+r.fault_mode+(vals.some((v,i)=>v!==current[i])?' · '+'Inputs changed — previous result':'');}
}

let playInterval = null;
let viewedRound = 44;

const esc = (text) => String(text).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num = (v, d=3) => Number.isFinite(Number(v)) && v!==null && v!==undefined ? Number(v).toFixed(d) : '—';
const options = (items) => items.map(([key,title]) => `<option value="${key}">${esc(title)}</option>`).join('');
const detail = (list,key) => list.find(x=>x[0]===key) || list[0];
const chartError = (container,msg) => {$(container).textContent=msg;};
function makeTable(summary) {
 const f=summary.fault_summary;
 const rows=[['Delivered packets','post_delivered',1],['mJ/packet','post_mj_packet',5],['Total energy (mJ)','post_energy_mj',3],['Service rounds ≥75%','post_service_rounds_75',2],['Sink-connected coverage','mean_post_connected_coverage',4],['Joint service+coverage','post_joint_service_coverage_75',2]];
 return `<table><thead><tr><th>Metric (faulted networks)</th>${ARMS.map(a=>`<th>${LABEL[a]}</th>`).join('')}</tr></thead><tbody>` +
   rows.map(([label,key,d]) => `<tr><td>${label}</td>${ARMS.map(a=>`<td>${num(f['avg_'+a+'_'+key],d)}</td>`).join('')}</tr>`).join('')+
   `</tbody></table><p class="mini">${summary.fault_topologies}/${summary.topologies} topologies with relay failures · Actual route changes: ${summary.true_route_changes}</p>`;
}
function outputTable(runs) {
 const rows=[['Delivered packets','post_delivered',0],['mJ/packet','post_mj_packet',5],['Energy (mJ)','post_energy_mj',3],['Connected coverage','mean_post_connected_coverage',4],['Actual route changes','accepted_rounds',0],['Sleeping sensor-rounds','sleep_sensor_rounds',0]];
 return `<table><thead><tr><th>Metric</th>${ARMS.map(a=>`<th>${LABEL[a]}</th>`).join('')}</tr></thead><tbody>`+
 rows.map(([label,key,d])=>`<tr><td>${label}</td>${ARMS.map(a=>`<td>${num(runs[a][key],d)}</td>`).join('')}</tr>`).join('')+
 `</tbody></table><p class="mini">${LABEL.v113}: ${num(runs.v113.v113_attempts,0)} ACO candidates evaluated; ${num(runs.v113.v113_accepted,0)} accepted.</p>`;
}
function yFormat(value, metric) {
 return metric==='post_mj_packet' || metric==='mean_post_connected_coverage' || metric==='connected_coverage' || metric==='sensing_coverage' || metric==='delivery_ratio' ? Number(value).toFixed(3) : Number(value).toFixed(Math.abs(value)<2 ? 2 : 1);
}
function legend(x0=42,y=20) {return ARMS.map((k,i)=>{const x=x0+[0,255,560][i];return `<line x1="${x}" y1="${y}" x2="${x+28}" y2="${y}" stroke="${COLORS[k]}" stroke-width="5" stroke-linecap="round"/><text class="legend" x="${x+36}" y="${y+6}">${LABEL[k]}</text>`;}).join('');}
function barSVG(values,metric,title) {
 const w=900,h=380,L=92,R=38,T=54,B=82;
 if (values.some(v=>!Number.isFinite(v))) return `<p class="fail">Missing benchmark data for ${esc(title)}.</p>`;
 const max=Math.max(1e-9,...values) * 1.12;
 const W=w-L-R,H=h-T-B;
 const Y=(val)=>T+H-Math.max(0,val)*H/max;
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(title)} three-ACO comparison" viewBox="0 0 ${w} ${h}">`;
 for(let i=0;i<=4;i++){let val=max*i/4,y=Y(val);svg+=`<line class="grid" x1="${L}" y1="${y}" x2="${w-R}" y2="${y}"/><text class="axis" text-anchor="end" x="${L-8}" y="${y+5}">${yFormat(val,metric)}</text>`;}
 const barW=104, centers=[215,430,645];
 ARMS.forEach((key,i)=>{let val=values[i], x=centers[i]-barW/2, y=Y(val), height=T+H-y;
 svg+=`<rect x="${x}" y="${y}" width="${barW}" height="${Math.max(height,0.5)}" rx="5" fill="${COLORS[key]}"><title>${LABEL[key]}: ${val}</title></rect>`;
 svg+=`<text class="barlabel" x="${centers[i]}" y="${Math.max(37,y-10)}" text-anchor="middle">${esc(num(val,detail(BENCHMARK_METRICS,metric)[2]))}</text>`;
 const lineParts={v69:['Reactive ACO'],v105:['Causal Reserve','Joint ACO'],v113:['Causal Efficiency','ACO']}[key];
 svg+=`<text class="axis" text-anchor="middle" x="${centers[i]}" y="${h-40}">${lineParts.map((v,j)=>`<tspan x="${centers[i]}" dy="${j?15:0}">${v}</tspan>`).join('')}</text>`;
 });
 return svg+`<text class="axis" text-anchor="middle" x="${(L+w-R)/2}" y="${h-7}">${esc(title)} · mean over faulted networks</text></svg>`;
}
function drawBenchmark() {
 if(!benchmarks)return;
 const set=$('benchmark-source').value, metric=$('benchmark-metric').value;
 const obj=benchmarks[set],f=obj.fault_summary;
 const vals=ARMS.map(a=>Number(f['avg_'+a+'_'+metric]));
 const title=detail(BENCHMARK_METRICS,metric)[1];
 $('benchmark-chart').innerHTML=barSVG(vals,metric,title);
 $('benchmark-meta').textContent=`Source: locked benchmark ${set==='holdout'?'Holdout':'Validation'} locked · ${obj.fault_topologies}/${obj.topologies} topologies with relay failures · ${set==='holdout'?'Independent holdout; not used for tuning':'Locked validation · 15/15 gates'} · Bars show means over faulted topologies.`;
}
function seriesValue(row,metric,running) {
 if(metric==='delivery_ratio')return Number(row.attempted)>0?row.delivered/row.attempted:0;
 if(metric==='cumulative_energy')return running;
 const v=row[metric];return v != null && Number.isFinite(Number(v)) ? Number(v) : null;
}
                                                                           
                                                                             
   
function chartSeries(runs,metric){
 const total=runs.v69.trace.length;
 if(!total || ARMS.some(a=>runs[a].trace.length!==total))
    throw Error('Benchmark trace length does not match round count');
 const seq={};let values=[];
 ARMS.forEach(a=>{
   let sum=0;
   seq[a]=runs[a].trace.map(row=>{
     sum+=Number(row.energy_mj)||0;
     const val=seriesValue(row,metric,sum);
     if(val!==null && Number.isFinite(val))values.push(val);
     return val;
   });
 });
 const max=Math.max(0,...values);
 let domain;
 if (['connected_coverage','sensing_coverage','delivery_ratio'].includes(metric)) domain = 1;
 else if (detail(TRIAL_METRICS,metric)[2] === 0) domain = max <= 4 ? Math.max(1,max) : 4*Math.ceil(max/4);
 else domain = max > 0 ? max*1.08 : 1;
 return {seq,total,domain};
}
function chartGlyph(x,y,arm,tooltip,small=false){
 const r=small?4.4:6.4,outer=small?1.45:2.15,fill=COLORS[arm];
 const title=`<title>${esc(tooltip)}</title>`;
                                                                        
 if(arm==='v105')return `<rect x="${(x-r).toFixed(2)}" y="${(y-r).toFixed(2)}" width="${(2*r).toFixed(2)}" height="${(2*r).toFixed(2)}" rx="1" fill="${fill}" stroke="#fff" stroke-width="${outer}">${title}</rect>`;
 if(arm==='v113')return `<polygon points="${x.toFixed(2)},${(y-r*1.2).toFixed(2)} ${(x+r).toFixed(2)},${(y+r*.8).toFixed(2)} ${(x-r).toFixed(2)},${(y+r*.8).toFixed(2)}" fill="${fill}" stroke="#fff" stroke-width="${outer}">${title}</polygon>`;
 return `<circle cx="${x.toFixed(2)}" cy="${y.toFixed(2)}" r="${r}" fill="${fill}" stroke="#fff" stroke-width="${outer}">${title}</circle>`;
}
function trialNumber(value, digits) {
 if (!Number.isFinite(value)) return '—';
 return value.toLocaleString('en-US', {maximumFractionDigits: digits});
}

function trialRoundTicks(total, plotWidth) {
 const count = Math.min(total, Math.max(2, Math.min(9, Math.floor(plotWidth / 68) + 1)));
 if (count === 1) return [1];
 return Array.from({length: count}, (_, i) => 1 + Math.round(i * (total - 1) / (count - 1)));
}

function trialPlot(arms, series, metric, lastRound, width, faultRounds) {
 const {seq, total, domain} = series;
 const [, label, digits] = detail(TRIAL_METRICS, metric);
 const left = 58, right = 18, top = 15, bottom = 28;
 const height = arms.length === 1 ? 174 : 258;
 const plotWidth = width - left - right, base = height - bottom;
 const X = i => left + i * plotWidth / Math.max(1, total-1);
 const Y = val => base - val * (base-top) / domain;
 const names = arms.map(arm => LABEL[arm]).join(', ');
 let svg = `<svg class="trial-plot" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(names+' · '+label+' · rounds 1 to '+lastRound)}">`;
 const divisions = digits === 0 ? Math.min(4, domain) : 4;
 for (let tick=0; tick<=divisions; tick++) {
   const val = domain * tick / divisions, y = Y(val);
   svg += `<line x1="${left}" y1="${y}" x2="${width-right}" y2="${y}" stroke="#d6e0eb" stroke-dasharray="4 5"/><text class="trial-tick" text-anchor="end" x="${left-8}" y="${y+4}">${trialNumber(val,digits)}</text>`;
 }
 for (const round of trialRoundTicks(total, plotWidth)) {
   svg += `<text class="trial-tick" data-tick-round="${round}" text-anchor="middle" x="${X(round-1)}" y="${base+19}">${round}</text>`;
 }
 if (arms.length > 1) {
   const x = X(lastRound-1);
   svg += `<line x1="${x}" x2="${x}" y1="${top}" y2="${base}" stroke="#879ab0" stroke-dasharray="2 5"/>`;
 }
 for (const round of faultRounds) {
   const x = X(round-1);
   svg += `<line data-fault-round="${round}" x1="${x}" x2="${x}" y1="${top}" y2="${base}" stroke="#b7620b" stroke-width="1.7" stroke-dasharray="5 4"><title>Relay failure at round ${round}</title></line>`;
 }
 const paths = [], markers = [];
 for (const arm of arms) {
   let path = '', started = false;
   for (let i=0; i<lastRound; i++) {
     const value = seq[arm][i];
     if (!Number.isFinite(value)) { started = false; continue; }
     const x = X(i), y = Y(value);
     path += `${started?'L':'M'}${x.toFixed(2)} ${y.toFixed(2)} `;
     started = true;
     if (i % 5 === 0 || i === lastRound-1) {
       markers.push(chartGlyph(x,y,arm,`${LABEL[arm]} · Round ${i+1} · ${trialNumber(value,digits)}`,i !== lastRound-1));
     }
   }
   const dash = arm === 'v105' ? '9 5' : (arms.length > 1 && arm === 'v113' ? '3 6' : '');
   paths.push(`<path data-algorithm="${arm}" d="${path}" fill="none" stroke="${COLORS[arm]}" stroke-width="2.8" stroke-linejoin="round" stroke-linecap="round" ${dash?'stroke-dasharray="'+dash+'"':''}/>`);
 }
 return svg + paths.join('') + markers.join('') + '</svg>';
}

function renderTrialFigures(runs, metric, lastRound, width, grouped) {
 const series = chartSeries(runs,metric);
 const [,label,digits] = detail(TRIAL_METRICS,metric);
 const unit = ['delivered','attempted'].includes(metric) ? 'packets' : (label.match(/\(([^)]+)\)$/) || [])[1] || '';
 const faultRounds = [...new Set((runs.v69.fault_events || []).map(e => Number(e.round))
   .filter(r => Number.isInteger(r) && r >= 1 && r <= series.total))].sort((a,b) => a-b);
 const eventText = faultRounds.length ? 'Relay failure at round ' + faultRounds.join(', ') : 'No relay failure scenario';
 let html = `<div class="trial-chart-info"><strong>${esc(label)}</strong><span class="${faultRounds.length?'trial-fault-key':''}">${esc(eventText)}</span></div>`;
 const groups = grouped ? [ARMS] : ARMS.map(arm => [arm]);
 for (const arms of groups) {
   const entries = arms.map(arm => {
     const value = series.seq[arm][lastRound-1];
     const valueText = trialNumber(value,digits) + (unit && Number.isFinite(value) ? ' '+unit : '');
     return `<div class="trial-summary"><strong class="trial-name"><i aria-hidden="true" class="trial-symbol ${arm}"></i>${esc(LABEL[arm])}</strong><span>Round ${lastRound} · <b>${esc(valueText)}</b></span></div>`;
   }).join('');
   html += '<figure class="trial-panel"><figcaption>'+entries+'</figcaption>'+
     trialPlot(arms,series,metric,lastRound,width,faultRounds)+'</figure>';
 }
 return html + '<div class="trial-axis-title">Simulation round</div>';
}

function renderTrialChart() {
 if (!latestTrial) return;
 const container = $('trial-chart'), style = getComputedStyle(container);
                                                                               
 const innerWidth = container.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight) - 26;
 const width = Math.max(180, Math.round(innerWidth));
 const grouped = $('trial-chart-mode').value === 'overlay';
 container.innerHTML = renderTrialFigures(latestTrial.runs,$('trial-metric').value,viewedRound,width,grouped);
}

function roundTable(runs,round,metric) {
 const metricName=detail(TRIAL_METRICS,metric)[1];
 const tr=ARMS.map(a=>runs[a].trace[round-1]);
 function display(a){const arr=runs[a].trace.slice(0,round);let sum=0;for(const row of arr)sum+=Number(row.energy_mj)||0;return seriesValue(arr[arr.length-1],metric,sum);}
 return `<table><thead><tr><th>Round ${round} · ${esc(metricName)}</th>${ARMS.map(a=>`<th>${LABEL[a]}</th>`).join('')}</tr></thead><tbody>`+
 `<tr><td>Value</td>${ARMS.map(a=>`<td>${num(display(a),detail(TRIAL_METRICS,metric)[2])}</td>`).join('')}</tr>`+
 `<tr><td>Delivered / offered</td>${tr.map(t=>`<td>${num(t.delivered,0)} / ${num(t.attempted,0)}</td>`).join('')}</tr>`+
 `<tr><td>Connected coverage</td>${tr.map(t=>`<td>${num(t.connected_coverage,4)}</td>`).join('')}</tr>`+
 `<tr><td>Round energy (mJ)</td>${tr.map(t=>`<td>${num(t.energy_mj,5)}</td>`).join('')}</tr>`+
 `</tbody></table>`;
}
function pauseReplay(){if(playInterval){clearInterval(playInterval);playInterval=null;} $('replay').textContent='▶ Replay 44 rounds';}
function drawTrial(){
 if(!latestTrial)return;
 const runs=latestTrial.runs,metric=$('trial-metric').value;
 const total=runs.v69.trace.length;
 viewedRound=Math.min(Math.max(1,viewedRound),total);
 $('round-control').value=String(viewedRound);
 $('round-number').textContent=`${viewedRound}/${total}`;
 try{renderTrialChart();
     $('round-table').innerHTML=roundTable(runs,viewedRound,metric);
     drawAlgorithmViews();}
 catch(e){chartError('trial-chart',e.message);}
}
function validateTrace(data){
 if(!data || data.paired!==true || !data.runs)throw Error('Results are not a valid paired comparison');
 if(ARMS.some(a=>!data.runs[a]||!Array.isArray(data.runs[a].trace)))throw Error('Benchmark lacks traces for all three policies');
 if(!data.geometry || !Array.isArray(data.geometry.nodes) || !Array.isArray(data.geometry.edges))throw Error('Benchmark lacks topology data');
 const reference=data.runs.v69;
 const finite=v=>typeof v==='number' && Number.isFinite(v);
 for(const a of ARMS){
   const r=data.runs[a];
   if(['seed','side','load_regime','traffic','fault_mode'].some(k=>r[k]!==reference[k]))throw Error('Unmatched simulation configuration');
   if(![r.energy_mj,r.delivered,r.generated,r.mean_post_connected_coverage,r.mean_post_sensing_coverage].every(finite))throw Error('Invalid simulation summary');
   if(r.energy_mj<0||r.delivered<0||r.generated<r.delivered||[r.mean_post_connected_coverage,r.mean_post_sensing_coverage].some(x=>x<0||x>1))throw Error('Out-of-range simulation summary');
   for(const row of r.trace){
     if(![row.round,row.attempted,row.delivered,row.energy_mj,row.sensing_coverage,row.connected_coverage,row.alive,row.route_changes_vs_v69,row.withheld_packets].every(finite))throw Error('Invalid simulation trace');
     if(row.energy_mj<0||row.delivered<0||row.attempted<row.delivered||[row.sensing_coverage,row.connected_coverage].some(x=>x<0||x>1))throw Error('Out-of-range simulation trace');
   }
 }
 const n=data.runs.v69.trace.length;
 if(n<1 || ARMS.some(a=>data.runs[a].trace.length!==n))throw Error('Inconsistent benchmark round counts');
 for(let i=0;i<n;i++){
   const ref=data.runs.v69.trace[i];
   for(const a of ARMS){const row=data.runs[a].trace[i];if(row.round!==ref.round||row.attempted!==ref.attempted)throw Error('Comparison data have unmatched rounds/load');}
 }
 return n;
}

                                                                                  
                                                                                   
                                                                                   
function topoSVG(geometry, failedIds, accent, label) {
 const nodes=geometry?.nodes || [];
 const edges=geometry?.edges || [];
 if (!nodes.length) return `<div class="mini">No topology geometry in the simulation result.</div>`;
 const nById=new Map(nodes.map(n=>[n.id,n]));
 const failed=new Set(failedIds);
 const xy=(n)=>({x:28+(Number(n.x)+2)*56,y:28+(2-Number(n.y))*56});
 let content=`<svg class="topology" role="img" aria-label="Simulated sensor network for ${esc(label)}; red indicates failed relays; edges are available radio links" viewBox="0 0 280 280" xmlns="http://www.w3.org/2000/svg">`;
 content+=`<rect x="28" y="28" width="224" height="224" rx="8" fill="#f3f8fc" stroke="#c3d3e3"/>`;
 for(const [a,b] of edges){const na=nById.get(a),nb=nById.get(b);if(!na||!nb)continue;
 const p=xy(na),q=xy(nb);
 content+=`<line x1="${p.x.toFixed(2)}" y1="${p.y.toFixed(2)}" x2="${q.x.toFixed(2)}" y2="${q.y.toFixed(2)}" stroke="#8398ad" stroke-width=".8" opacity=".56"/>`;
 }
 for(const node of nodes){const p=xy(node);if(node.id===0)continue;
 const bad=failed.has(node.id),fill=bad?'#ec6a77':accent;
 content+=`<circle cx="${p.x.toFixed(2)}" cy="${p.y.toFixed(2)}" r="${bad?5.7:4.3}" fill="${fill}" opacity="${bad?1:.8}" stroke="#ffffff" stroke-width="1"><title>Sensor ${node.id}${bad?' · failed relay':' · individual battery states unavailable'}</title></circle>`;
 if(bad)content+=`<path d="M${(p.x-2.5).toFixed(2)},${(p.y-2.5).toFixed(2)}l5,5m0,-5l-5,5" stroke="#142234" stroke-width="1.3"/>`;
 }
 const sink=xy(nById.get(0));
 content+=`<circle class="sink-pulse" cx="${sink.x.toFixed(2)}" cy="${sink.y.toFixed(2)}" r="10" fill="#f8ba66" opacity=".25"/><circle cx="${sink.x.toFixed(2)}" cy="${sink.y.toFixed(2)}" r="6.5" fill="#f8ba66" stroke="#a66b15" stroke-width="1.3"><title>Sink · node 0</title></circle>`;
 content+=`<text x="140" y="18" text-anchor="middle" font-size="11" fill="#334e68">Available radio links · ${nodes.length-1} sensor</text></svg>`;
 return content;
}
function sparkSVG(trace,round,field,maxValue,color,label){
 const w=290,h=74,pad=9,bot=15,innerH=h-bot-pad,innerW=w-2*pad;
 const values=trace.map(row=>Number(row[field])||0);const ymax=Math.max(1,maxValue);
 const x=i=>pad+i*innerW/Math.max(1,values.length-1);
 const y=v=>pad+innerH*(1-Math.min(v/ymax,1));
 const path=values.slice(0,round).map((v,i)=>`${i?'L':'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(' ');
 const selected=values[round-1]||0;
 return `<svg class="spark" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(label)} across viewed rounds" viewBox="0 0 ${w} ${h}">
 <line x1="${pad}" y1="${pad+innerH}" x2="${w-pad}" y2="${pad+innerH}" stroke="#4c6680" stroke-width="1"/>
 <path d="${path}" fill="none" stroke="${color}" stroke-width="2.8" stroke-linejoin="round"/>
 <circle cx="${x(round-1).toFixed(1)}" cy="${y(selected).toFixed(1)}" r="4" fill="${color}" stroke="#e7f4ff" stroke-width="1.1"/>
 <text x="8" y="${h-2}" font-size="10" fill="#526a83">Round 1</text><text x="${w-6}" y="${h-2}" text-anchor="end" font-size="10" fill="#526a83">Round ${values.length}</text></svg>`;
}
function drawAlgorithmViews(){
 const container=$('algorithm-views');if(!container||!latestTrial)return;
 const runs=latestTrial.runs,geometry=latestTrial.geometry;
 const maxDelivered=Math.max(1,...ARMS.flatMap(a=>runs[a].trace.map(r=>Number(r.delivered)||0)));
 const maxEnergy=Math.max(.0001,...ARMS.flatMap(a=>runs[a].trace.map(r=>Number(r.energy_mj)||0)));
 container.innerHTML=ARMS.map(a=>{
  const run=runs[a],row=run.trace[viewedRound-1];
                                                                           
  const failed=new Set(run.trace.slice(0,viewedRound).flatMap(r=>r.fault_events_now||[]));
  const ratio=Number(row.attempted)>0?100*Number(row.delivered)/Number(row.attempted):0;
  const cover=100*(Number(row.connected_coverage)||0);
  return `<article class="algo-card" style="border-top:3px solid ${COLORS[a]}">
  <h3>${LABEL[a]}</h3><div class="algo-subtitle">${ALGORITHM_DESC[a]}</div>
  ${topoSVG(geometry,failed,COLORS[a],LABEL[a])}
  <div class="algo-caption">🟡 Sink · ● sensor · <span style="color:#ec6a77">● relay failure</span> · Round ${viewedRound}</div>
  <div class="telemetry">
  <div><small>Delivered / demand</small><strong>${num(row.delivered,0)} / ${num(row.attempted,0)}</strong></div>
  <div><small>Round energy</small><strong>${num(row.energy_mj,4)} mJ</strong></div>
  <div><small>Connected coverage</small><strong>${num(cover,1)}%</strong></div>
  <div><small>Awake / live sensors</small><strong>${num(row.awake_sensors,0)} / ${num(row.alive,0)}</strong></div>
  </div>
  <div class="algo-caption">Delivery ratio by round: ${num(ratio,1)}%</div><div class="capacity"><i style="background:${COLORS[a]};width:${Math.max(0,Math.min(100,ratio))}%"></i></div>
  <div class="algo-caption">Deliveries over time</div>${sparkSVG(run.trace,viewedRound,'delivered',maxDelivered,COLORS[a],`${LABEL[a]} · delivered packets`)}
  <div class="algo-caption">Energy per round</div>${sparkSVG(run.trace,viewedRound,'energy_mj',maxEnergy,COLORS[a],`${LABEL[a]} · energy`)}
  <div class="algo-caption">Route changes versus Reactive ACO: <strong>${num(row.route_changes_vs_v69,0)}</strong> nodes · Standby packets: ${num(row.withheld_packets,0)}</div>
  </article>`;
 }).join('');
}


                                                                                     
let lockedCoverage={validation:null,holdout:null};
let trialCoverage=[];
let activeTrialSignature=null;
const COVERAGE_LABEL={connected:'Sink-connected coverage',sensing:'Sensing coverage'};
                                                                        
                                                                           
                                                                          
function seedAxis(rows,X,top,plotH,w,h){
 const groups=[];
 for(let i=0;i<rows.length;i++){
  const side=rows[i].side;
  if(!groups.length||groups[groups.length-1].side!==side)groups.push({side,start:i,end:i});
  else groups[groups.length-1].end=i;
 }
 const spacing=rows.length>1?X(1)-X(0):Infinity;
 const stride=Math.max(1,Math.ceil(105/spacing));
 let out='';
 for(let g=0;g<groups.length;g++){
  const group=groups[g];
  if(g>0){const cut=(X(group.start-1)+X(group.start))/2;
   out+=`<line x1="${cut}" y1="${top}" x2="${cut}" y2="${top+plotH}" stroke="#95aac0" stroke-width="1.5" stroke-dasharray="5 6"/>`;
  }
  for(let i=group.start;i<=group.end;i++){
   if((i-group.start)%stride!==0)continue;
   const x=X(i),seed=String(rows[i].seed);
   out+=`<text class="axis seed-tick" x="${x}" y="${top+plotH+24}" text-anchor="middle"><title>Grid ${group.side}×${group.side}, seed ${seed}</title>${esc(seed)}</text>`;
  }
  const center=(X(group.start)+X(group.end))/2;
  out+=`<text class="axis seed-group-label" x="${center}" y="${top+plotH+54}" text-anchor="middle">Grid ${group.side}×${group.side}</text>`;
 }
 return out+`<text class="axis" x="${w/2}" y="${h-7}" text-anchor="middle">Seed (short label) · Grid size</text>`;
}
function coveragePlot(rows,kind,description){
 if(!rows.length)return '<p class="mini">No seeds match this filter.</p>';
 const w=Math.max(950,145+rows.length*54),h=400,L=76,R=34,T=50,B=106;
 const W=w-L-R,H=h-T-B,X=i=>L+(i+.5)*W/rows.length,Y=v=>T+H-Math.max(0,Math.min(1,Number(v)))*H;
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(description)} – ${esc(COVERAGE_LABEL[kind])} by seed" width="${w}" viewBox="0 0 ${w} ${h}">`;
 for(let i=0;i<=4;i++){const v=i/4,y=Y(v);svg+=`<line class="grid" x1="${L}" y1="${y}" x2="${w-R}" y2="${y}"/><text class="axis" x="${L-9}" y="${y+4}" text-anchor="end">${i*25}%</text>`;}
 ARMS.forEach((a,idx)=>{
   const pts=rows.map((r,i)=>`${X(i).toFixed(1)},${Y(r[kind][a]).toFixed(1)}`).join(' ');
   svg+=`<polyline points="${pts}" fill="none" stroke="${COLORS[a]}" stroke-width="${idx===2?3.1:2.4}" ${idx===1?'stroke-dasharray="6 4"':''}/>`;
   rows.forEach((r,i)=>{const value=r[kind][a];svg+=`<circle class="seed-dot" cx="${X(i)}" cy="${Y(value)}" r="${idx===2?4.6:3.6}" fill="${COLORS[a]}"><title>${esc(LABEL[a])}: seed ${r.seed}, grid ${r.side}×${r.side}, ${COVERAGE_LABEL[kind]} = ${(value*100).toFixed(2)}%</title></circle>`;});
 });
 svg+=seedAxis(rows,X,T,H,w,h)+legend(70,21)+'</svg>';
 return svg;
}

                                                                      
                                                                     
function singleSeedCoveragePlot(rows,kind,algorithm,description){
 const w=Math.max(950,145+rows.length*54),h=330,L=76,R=34,T=42,B=100;
 const W=w-L-R,H=h-T-B;
 const X=i=>L+(i+.5)*W/rows.length;
 const Y=value=>T+H-(Number(value)*H);
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(description)} · ${esc(LABEL[algorithm])} · ${esc(COVERAGE_LABEL[kind])} by seed, scale 0 to 100%" width="${w}" viewBox="0 0 ${w} ${h}">`;
 for(let i=0;i<=4;i++){
  const y=Y(i/4);
  svg+=`<line class="grid" x1="${L}" y1="${y}" x2="${w-R}" y2="${y}"/><text class="axis" text-anchor="end" x="${L-9}" y="${y+4}">${i*25}%</text>`;
 }
 const values=rows.map(r=>Number(r[kind][algorithm]));
 if(values.some(v=>!Number.isFinite(v)||v<0||v>1))return '<p class="fail">Invalid per-seed coverage data.</p>';
 svg+=`<polyline fill="none" stroke="${COLORS[algorithm]}" stroke-width="3.1" stroke-linejoin="round" stroke-linecap="round" points="${values.map((v,i)=>`${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(' ')}"/>`;
 values.forEach((v,i)=>{
  const tooltip=`${LABEL[algorithm]} | seed ${rows[i].seed} | ${rows[i].side}×${rows[i].side} | ${(100*v).toFixed(3)}%`;
  const x=X(i),y=Y(v);
  if(algorithm==='v105')svg+=`<rect x="${x-4.1}" y="${y-4.1}" width="8.2" height="8.2" fill="${COLORS[algorithm]}" stroke="#fff" stroke-width="1"><title>${esc(tooltip)}</title></rect>`;
  else if(algorithm==='v113')svg+=`<polygon points="${x},${y-5.5} ${x-5.2},${y+4.3} ${x+5.2},${y+4.3}" fill="${COLORS[algorithm]}" stroke="#fff" stroke-width="1"><title>${esc(tooltip)}</title></polygon>`;
  else svg+=`<circle cx="${x}" cy="${y}" r="4.2" fill="${COLORS[algorithm]}" stroke="#fff" stroke-width="1"><title>${esc(tooltip)}</title></circle>`;
 });
 svg+=seedAxis(rows,X,T,H,w,h)+'</svg>';
 return svg;
}
function coverageCharts(rows,kind,description,mode){
 if(mode==='overlay')return coveragePlot(rows,kind,description);
 if(!rows.length)return '<p class="mini">No seeds match this filter.</p>';
 return `<div class="seed-algorithm-list">${ARMS.map((a,i)=>{
   const values=rows.map(r=>Number(r[kind][a])*100);
   const avg=values.every(Number.isFinite)?values.reduce((p,v)=>p+v,0)/values.length:null;
   return `<section class="seed-algorithm-panel" data-algorithm="${a}" aria-label="${esc(LABEL[a])}">
    <div class="seed-algorithm-heading"><div><span class="seed-algorithm-swatch" style="background:${COLORS[a]}"></span><strong>${i+1}. ${esc(LABEL[a])}</strong></div><span class="seed-algorithm-average">Mean ${num(avg,2)}%</span></div>
    <div class="seed-algorithm-plot">${singleSeedCoveragePlot(rows,kind,a,description)}</div>
   </section>`;
 }).join('')}</div>`;
}
function coverageDeltaTable(rows,kind){
 const comparisons=[['v105','v69','Causal Reserve Joint ACO − Reactive ACO'],['v113','v69','Causal Efficiency ACO − Reactive ACO'],['v113','v105','Causal Efficiency ACO − Causal Reserve Joint ACO']];
 return `<div class="seed-delta-header"><h3>Coverage differences by seed</h3><p class="mini">Unit: <strong>percentage points (pp)</strong>; positive means the first algorithm has higher coverage. A negative value is not automatically a validation failure.</p></div>`+
 `<div class="scroll seed-delta-scroll"><table class="seed-delta-table"><thead><tr><th>Seed</th><th>Grid</th>${comparisons.map(c=>`<th>Δ ${esc(c[2])}</th>`).join('')}<th>Maximum difference</th></tr></thead><tbody>`+
 rows.map(r=>{
   const vals=ARMS.map(a=>Number(r[kind][a]));
   const diff=maxmin=>Number.isFinite(maxmin)?(maxmin*100).toFixed(2)+' pp':'—';
   const td=comparisons.map(([first,second])=>{
    const p=Number(r[kind][first]),q=Number(r[kind][second]);
    if(!Number.isFinite(p)||!Number.isFinite(q))return '<td>—</td>';
    const delta=100*(p-q),display=Math.abs(delta)<0.005?'0.00':Math.abs(delta).toFixed(2);
    const polarity=Math.abs(delta)<0.005?'same':delta>0?'positive':'negative';
    return `<td class="delta-${polarity}">${delta>0.00005&&display!=='0.00'?'+':delta<-0.00005&&display!=='0.00'?'−':''}${display} pp</td>`;
   }).join('');
   return `<tr><td>${r.seed}</td><td>${r.side}×${r.side}</td>${td}<td>${diff(vals.every(Number.isFinite)?Math.max(...vals)-Math.min(...vals):NaN)}</td></tr>`;
 }).join('')+'</tbody></table></div>';
}

function coverageTable(rows,kind){
 return `<table><thead><tr><th>Seed</th><th>Grid</th><th>Load</th><th>Traffic</th><th>Relay failure</th>${ARMS.map(a=>`<th>${LABEL[a]}</th>`).join('')}</tr></thead><tbody>`+
 rows.map(r=>`<tr><td>${r.seed}</td><td>${r.side}×${r.side}</td><td>${esc(r.regime)}</td><td>${esc(r.traffic)}</td><td>${esc(r.fault)}</td>${ARMS.map(a=>`<td>${num(100*r[kind][a],2)}%</td>`).join('')}</tr>`).join('')+'</tbody></table>';
}
function renderLockedSeeds(){
 const split=$('seed-coverage-source').value,side=$('seed-coverage-side').value,kind=$('seed-coverage-kind').value;
 const src=lockedCoverage[split];if(!src)return;
 const rows=src.rows.filter(r=>side==='all'||String(r.side)===side).sort((a,b)=>a.side-b.side||a.seed-b.seed);
 $('seed-coverage-info').textContent=`${split==='holdout'?'Independent holdout':'Locked validation'} · ${rows.length} seed · ${COVERAGE_LABEL[kind]} post-fault mean · one point per seed per algorithm. The 7×7 grid is not in the original set.`;
 $('seed-coverage-chart').innerHTML=coverageCharts(rows,kind,'Sealed data '+split,$('seed-coverage-mode').value);
 $('seed-coverage-table').innerHTML=coverageTable(rows,kind);
 $('seed-coverage-deltas').innerHTML=coverageDeltaTable(rows,kind);
}
async function loadLockedCoverage(){
 for (const split of ['validation','holdout']){
  const res=await fetch('/api/v113/coverage_seeds?set='+split,{cache:'no-store'});
  const data=await res.json();if(!res.ok)throw Error(data.error||'Unable to load per-seed coverage');
  if(!Array.isArray(data.rows))throw Error('Invalid per-seed coverage data');
  lockedCoverage[split]=data;
 }
 renderLockedSeeds();
}
function signatureFor(run){return [run.side,run.load_regime,run.traffic,run.fault_mode].join('|');}
function recordSeedResult(data){
 const runs=data.runs,runsig=signatureFor(runs.v69)+'|greedy='+Boolean(data.greedy)+'|hc='+Boolean(data.hill_climbing)+'|factorial='+Boolean(data.factorial_mode);
 if(activeTrialSignature!==runsig){activeTrialSignature=runsig;trialCoverage=[];}
 const row={seed:runs.v69.seed,side:runs.v69.side,regime:runs.v69.load_regime,traffic:runs.v69.traffic,fault:runs.v69.fault_mode,
  connected:{},sensing:{}};
 for(const a of ARMS){row.connected[a]=Number(runs[a].mean_post_connected_coverage);row.sensing[a]=Number(runs[a].mean_post_sensing_coverage);
  if(!Number.isFinite(row.connected[a])||!Number.isFinite(row.sensing[a]))throw Error('Missing coverage data for '+LABEL[a]);}
 trialCoverage=trialCoverage.filter(x=>x.seed!==row.seed);
 trialCoverage.push(row);trialCoverage.sort((a,b)=>a.seed-b.seed);
 renderLiveSeeds();
}
function renderLiveSeeds(){
 if(!trialCoverage.length)return;
 $('live-seed-block').hidden=false;
 const kind=$('live-seed-kind').value;
 const oneSeed=trialCoverage.length===1 && latestTrial?.runs && Number(latestTrial.runs.v69.seed)===trialCoverage[0].seed;
 $('live-seed-meta').textContent=`Independent trial · Greedy ${latestTrial?.greedy?'ON':'OFF'} · HC ${latestTrial?.hill_climbing?'ON':'OFF'} · ${trialCoverage.length} seed · ${trialCoverage[0].side}×${trialCoverage[0].side} · ${trialCoverage[0].regime} · ${trialCoverage[0].traffic} · ${trialCoverage[0].fault} · ${COVERAGE_LABEL[kind]} · ${oneSeed?'chart by round because only one seed has run':'chart by seed'} · locked dataset unchanged.`;
 $('live-seed-chart').innerHTML=oneSeed
   ?coverageRoundCharts(latestTrial.runs,kind,$('live-seed-mode').value)
   :coverageCharts(trialCoverage,kind,'Latest seeds',$('live-seed-mode').value);
 $('live-seed-table').innerHTML=coverageTable(trialCoverage,kind);
 $('live-seed-deltas').innerHTML=coverageDeltaTable(trialCoverage,kind);
}

                                                                         
                                                                       
                                                                       
   
function coverageRoundPlot(runs,kind,armList,description){
 const metric=kind==='sensing'?'sensing_coverage':'connected_coverage';
 const trace=runs[armList[0]]?.trace||[];
 const n=trace.length;
 if(n<2||armList.some(a=>!Array.isArray(runs[a]?.trace)||runs[a].trace.length!==n))
    return '<p class="fail">Insufficient round data to draw chart.</p>';
 const w=950,h=326,L=72,R=38,T=30,B=80,W=w-L-R,H=h-T-B;
 const X=i=>L+i*W/(n-1),Y=value=>T+H-(value*H);
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(description)}: ${esc(COVERAGE_LABEL[kind])} across ${n} rounds, common scale 0–100%" viewBox="0 0 ${w} ${h}">`;
 for(let i=0;i<=4;i++){const y=Y(i/4);svg+=`<line class="grid" x1="${L}" y1="${y}" x2="${w-R}" y2="${y}"/><text class="axis" x="${L-10}" y="${y+4}" text-anchor="end">${i*25}%</text>`;}
 const step=Math.max(1,Math.ceil((n-1)/8));
 for(let k=0;k<n;k+=step){svg+=`<text class="axis" x="${X(k)}" y="${T+H+22}" text-anchor="middle">${k+1}</text>`;}
 svg+=`<text class="axis" x="${w/2}" y="${h-12}" text-anchor="middle">Simulation round</text>`;
 const faults=runs.v69.fault_events||[];
 for(const f of faults){const round=Number(f.round);if(round>=1&&round<=n){const x=X(round-1);
  svg+=`<line x1="${x}" x2="${x}" y1="${T}" y2="${T+H}" stroke="#d78628" stroke-width="1.5" stroke-dasharray="4 5"><title>Relay failure at round ${round}</title></line>`;
 }}
 armList.forEach((arm,index)=>{
  const values=runs[arm].trace.map(r=>Number(r[metric]));
  if(values.some(v=>!Number.isFinite(v)||v<0||v>1))throw Error('Invalid coverage by round: '+LABEL[arm]);
  svg+=`<polyline fill="none" stroke="${COLORS[arm]}" stroke-width="2.8" ${arm==='v105'?'stroke-dasharray="8 5"':''} stroke-linecap="round" stroke-linejoin="round" points="${values.map((v,i)=>`${X(i).toFixed(2)},${Y(v).toFixed(2)}`).join(' ')}"/>`;
  values.forEach((v,i)=>{if(i%Math.max(1,Math.floor(n/24))!==0&&i!==n-1)return;
    svg+=chartGlyph(X(i),Y(v),arm,`${LABEL[arm]} · round ${i+1}: ${(v*100).toFixed(2)}%`,true);});
 });
 return svg+'</svg>';
}
function coverageRoundCharts(runs,kind,mode){
 if(mode==='overlay'){
  return `<div class="seed-single-explanation">Viewing <strong>the same seed</strong>: three algorithms on a chart over <strong>simulation rounds</strong>, not multiple seeds.</div>`+
    coverageRoundPlot(runs,kind,ARMS,'Three-ACO comparison on one seed');
 }
 return `<div class="seed-single-explanation">Only <strong>1 seed</strong>, so the chart displays <strong>coverage across 44 simulation rounds</strong>. To compare coverage <strong>by seed</strong>, click <strong>“Run three consecutive seeds”</strong> above. These are per-round coverage values; the table below shows <strong>post-fault means</strong>, which are different metrics.</div>`+
  `<div class="seed-algorithm-list">${ARMS.map((arm,i)=>{
   const values=runs[arm].trace.map(r=>Number(r[kind==='sensing'?'sensing_coverage':'connected_coverage'])*100);
   const avg=values.reduce((a,b)=>a+b,0)/values.length;
   return `<section class="seed-algorithm-panel" data-algorithm="${arm}" aria-label="${esc(LABEL[arm])}">
     <div class="seed-algorithm-heading"><div><span class="seed-algorithm-swatch" style="background:${COLORS[arm]}"></span><strong>${i+1}. ${esc(LABEL[arm])}</strong></div><span class="seed-algorithm-average">Mean ${num(avg,2)}% across ${values.length} rounds</span></div>
     <div class="seed-algorithm-plot">${coverageRoundPlot(runs,kind,[arm],LABEL[arm])}</div>
    </section>`;
  }).join('')}</div>`;
}

function exportLiveSeedCSV(){
 if(!trialCoverage.length)return;
 const fields=['seed','side','regime','traffic','fault','factorial_mode','greedy','hc'];
 for(const kind of ['sensing','connected'])for(const a of ARMS)fields.push(`${CSV_NAMES[a]}_${kind}`);
 const lines=[fields.join(',')];
 for(const r of trialCoverage){const vals=[r.seed,r.side,r.regime,r.traffic,r.fault,latestTrial?.factorial_mode?1:0,latestTrial?.greedy?1:0,latestTrial?.hill_climbing?1:0];
  for(const kind of ['sensing','connected'])for(const a of ARMS)vals.push(r[kind][a]);
  lines.push(vals.join(','));}
 const blob=new Blob([lines.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');
 a.href=url;a.download=`aco_wsn_coverage_by_seed_G_${latestTrial?.greedy?'ON':'OFF'}_HC_${latestTrial?.hill_climbing?'ON':'OFF'}.csv`;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function showSimulation(data){
 const total=validateTrace(data);
 latestTrial=data;viewedRound=total;
 $('round-control').max=String(total);
 $('replay').textContent=`▶ Replay ${total} rounds`;
 $('trial').innerHTML=outputTable(data.runs)+`<p class="note">Greedy ${data.greedy?'ON':'OFF'} · Hill Climbing ${data.hill_climbing?'ON · refine tree after original policy':'OFF'}. Algorithm locked before holdout: ${data.deployed_policy.includes('v113')?LABEL.v113:LABEL.v69}. All three algorithms share traffic and fault schedules. New-seed trials do not alter validation/holdout.</p>`;
 $('trial-metric').value='delivered';$('live-charts').hidden=false;
 $('trial-meta').textContent=`Source: new simulation · Greedy ${data.greedy?'ON':'OFF'} · HC ${data.hill_climbing?'ON':'OFF'} · Seed ${data.runs.v69.seed}, grid ${data.runs.v69.side}×${data.runs.v69.side}, traffic ${data.runs.v69.traffic}, fault ${data.runs.v69.fault_mode} · ${total} rounds.`;
 drawTrial();recordSeedResult(data);syntheticIdentity();
 return total;
}
async function runMulti(){
 if(playInterval)pauseReplay();
 const one=$('run'),many=$('run-multi');one.disabled=many.disabled=$('run-factorial').disabled=true;
 const base=Number($('seed').value);
 if(!$('seed').value.trim()||!Number.isInteger(base)||base<0||base+2>999999){$('trial-status').textContent='Use a seed from 0 to 999997 to run three seeds.';one.disabled=many.disabled=$('run-factorial').disabled=false;return;}
 const config=['side','regime','traffic','fault','synthetic-hc','synthetic-greedy'].map(id=>$(id).value);
 try{
  for(let i=0;i<3;i++){
   $('trial-status').textContent=`Running seed ${base+i} (${i+1}/3) on grid ${config[0]}×${config[0]}; 7×7 may take longer…`;
   const params=new URLSearchParams({seed:String(base+i),side:config[0],regime:config[1],traffic:config[2],fault:config[3],hc:config[4],greedy:config[5]});
   const res=await fetch('/api/v113/simulate?'+params,{cache:'no-store'}),data=await res.json();
   if(!res.ok)throw Error(data.error||'Seed run failed '+(base+i));
   showSimulation(data);
  }
  $('trial-status').textContent=`Finished three seeds ${base}, ${base+1}, ${base+2}. View the coverage-by-seed chart below.`;
 }catch(e){$('trial-status').textContent=`Multi-seed run interrupted: ${e.message}. Completed seeds remain visible.`;}
 finally{one.disabled=many.disabled=$('run-factorial').disabled=false;}
}

let factorialCSVRows=null;
function downloadFactorialCSV(){
 if(!factorialCSVRows||!factorialCSVRows.length)return;
 const cols=Object.keys(factorialCSVRows[0]);
 const quote=v=>'"'+String(v??'').replace(/"/g,'""')+'"';
 const csv='\uFEFF'+[cols,...factorialCSVRows.map(row=>cols.map(k=>row[k]))].map(row=>row.map(quote).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8;'}));
 const link=document.createElement('a');link.href=url;link.download='synthetic_12_configurations_seed_'+factorialCSVRows[0].seed+'.csv';document.body.appendChild(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
async function runFactorial(){
 pauseReplay();
 const buttons=['run','run-multi','run-factorial'].map($);buttons.forEach(b=>b.disabled=true);
 const q=new URLSearchParams();['seed','side','regime','traffic','fault'].forEach(k=>q.set(k,$(k).value));
 const output=$('synthetic-factorial-results');const results=[];
 try{
  for(const [g,h] of [[0,0],[1,0],[0,1],[1,1]]){
   $('trial-status').textContent=`Running comparison of 12 configurations (${results.length+1}/4) · Greedy ${g?'ON':'OFF'} · HC ${h?'ON':'OFF'}…`;
   q.set('greedy',g);q.set('hc',h);
   const response=await fetch('/api/v113/simulate?'+q,{cache:'no-store'}),data=await response.json();
   if(!response.ok)throw Error(data.error||'Configuration failed');
   validateTrace(data);
   const r=data.runs.v69;
   if(data.greedy!==Boolean(g)||data.hill_climbing!==Boolean(h)||data.factorial_mode!==true||String(r.seed)!==String(Number(q.get('seed')))||String(r.side)!==q.get('side')||r.load_regime!==q.get('regime')||r.traffic!==q.get('traffic')||r.fault_mode!==q.get('fault'))throw Error('Response does not match requested configuration');
   results.push({g,h,data});
  }
  const rows=ARMS.flatMap(a=>results.map(({g,h,data})=>{const r=data.runs[a],base=results[0].data.runs[a];return `<tr><td style="color:${COLORS[a]}">${esc(LABEL[a]+(g?' + Greedy':'')+(h?' + Hill Climbing':''))}</td><td>${num(r.energy_mj,3)}</td><td>${base.energy_mj>0?num(100*(base.energy_mj-r.energy_mj)/base.energy_mj,2)+'%':'—'}</td><td>${r.delivered}/${r.generated}</td><td>${num(100*r.mean_post_connected_coverage,2)}%</td><td>${r.greedy_removed??0}</td><td>${r.hc_moves??0}</td></tr>`;}));
  output.innerHTML=`<h3>12-configuration comparison · seed ${esc(q.get('seed'))} · ${esc(q.get('side'))}×${esc(q.get('side'))}</h3><p class="mini">Same seed, load and fault schedule. Energy is for the full run; coverage is the post-event mean. Each ACO is compared with its original policy. Excluded from locked validation.</p><table><thead><tr><th>Configuration</th><th>Energy (mJ)</th><th>Energy saving</th><th>Delivered / potential demand</th><th>Connected coverage</th><th>Source removals by Greedy</th><th>HC moves</th></tr></thead><tbody>${rows.join('')}</tbody></table>`;
  factorialCSVRows=ARMS.flatMap(a=>results.map(({g,h,data})=>{const r=data.runs[a];return {seed:r.seed,side:r.side,load_regime:r.load_regime,traffic:r.traffic,fault_mode:r.fault_mode,algorithm:LABEL[a],greedy:g,hill_climbing:h,rounds:r.trace.length,energy_mj:r.energy_mj,baseline_energy_mj:results[0].data.runs[a].energy_mj,energy_saving_percent:results[0].data.runs[a].energy_mj>0?100*(1-r.energy_mj/results[0].data.runs[a].energy_mj):null,delivered_packets:r.delivered,potential_packets:r.generated,mean_post_connected_coverage:r.mean_post_connected_coverage,greedy_removed:r.greedy_removed??0,hc_moves:r.hc_moves??0};}));
  $('synthetic-factorial-csv').hidden=false;$('synthetic-factorial-csv').disabled=false;
  output.hidden=false;syntheticIdentity();$('trial-status').textContent='All 12 configurations completed. The comparison table is above; the individual-run chart is unchanged.';
 }catch(e){$('trial-status').textContent='12-configuration comparison failed: '+e.message+(output.hidden?'':' · The table shows the previous successful result, not the newly selected settings.');}
 finally{buttons.forEach(b=>b.disabled=false);}
}

async function init(){
 $('benchmark-metric').innerHTML=options(BENCHMARK_METRICS);
 $('trial-metric').innerHTML=options(TRIAL_METRICS);
 $('benchmark-source').addEventListener('change',drawBenchmark);
 $('benchmark-metric').addEventListener('change',drawBenchmark);
 $('trial-metric').addEventListener('change',drawTrial);
 $('trial-chart-mode').addEventListener('change',drawTrial);
 if (typeof ResizeObserver !== 'undefined') {
   let lastWidth = -1;
   new ResizeObserver(([entry]) => {
     if (entry.contentRect.width !== lastWidth) {
       lastWidth = entry.contentRect.width;
       renderTrialChart();
     }
   }).observe($('trial-chart'));
 } else {
   window.addEventListener('resize',renderTrialChart);
 }
 $('round-control').addEventListener('input',()=>{pauseReplay();viewedRound=Number($('round-control').value);drawTrial();});
 $('replay').addEventListener('click',()=>{
   if(playInterval){pauseReplay();return;}
   if(!latestTrial)return;
   const total=latestTrial.runs.v69.trace.length;
   viewedRound=1;drawTrial();$('replay').textContent='⏸ Pause replay';
   playInterval=setInterval(()=>{if(viewedRound>=total){pauseReplay();return;}viewedRound++;drawTrial();},150);
 });
 $('csv-export').addEventListener('click',downloadCSV);
 $('synthetic-factorial-csv').addEventListener('click',downloadFactorialCSV);
 $('run-multi').addEventListener('click',runMulti);
 $('run-factorial').addEventListener('click',runFactorial);
 $('live-seed-kind').addEventListener('change',renderLiveSeeds);
 $('live-seed-mode').addEventListener('change',renderLiveSeeds);
 $('live-seed-export').addEventListener('click',exportLiveSeedCSV);
 for(const id of ['seed-coverage-source','seed-coverage-side','seed-coverage-kind','seed-coverage-mode'])$(id).addEventListener('change',renderLockedSeeds);
 $('run').addEventListener('click',runTrial);for(const id of ['seed','side','regime','traffic','fault','synthetic-greedy','synthetic-hc'])$(id).addEventListener('input',syntheticIdentity);
 try{
  const health=await fetch('/api/health',{cache:'no-store'});
  if(health.ok && (await health.json()).synthetic_ready===false){
   $('run').disabled=$('run-multi').disabled=$('run-factorial').disabled=true;
   $('trial-status').textContent='Compatible NumPy is missing. Close the demo, run START_FOR_ALL.bat and select Y to install. Locked data and Intel Lab remain available.';
  }
 }catch(e){                                                      }
 try{await loadLockedCoverage();}catch(e){$('seed-coverage-chart').textContent='Could not load per-seed coverage: '+e.message;}
 try{
  const res=await fetch('/api/v113/results',{cache:'no-store'}),x=await res.json();
  if(!res.ok)throw Error(x.error||'Could not load locked data');
  benchmarks=x;
  const vals=Object.values(x.selection.checks);
  $('gates').textContent=vals.filter(Boolean).length+'/15';
  $('selected').textContent=x.selection.approved?LABEL.v113:LABEL.v69;
  $('routes').textContent=x.validation.true_route_changes;
  $('count').textContent=x.holdout.topologies;
  $('validation').innerHTML=makeTable(x.validation);
  $('holdout').innerHTML=makeTable(x.holdout);
  $('checks').innerHTML=`<table><thead><tr><th>Gate</th><th>Status</th></tr></thead><tbody>${Object.entries(x.selection.checks).map(([k,v])=>`<tr><td>${esc(k)}</td><td class="${v?'pass':'fail'}">${v?'PASS':'FAIL'}</td></tr>`).join('')}</tbody></table>`;
  drawBenchmark();
 }catch(e){$('validation').textContent=e.message;chartError('benchmark-chart',e.message);$('benchmark-meta').textContent='Could not verify benchmark data.';}
}
async function runTrial(){
 pauseReplay();
 const btn=$('run'),multi=$('run-multi');btn.disabled=multi.disabled=$('run-factorial').disabled=true;
 $('trial-status').textContent='Running three ACOs with matched seed, load and fault schedule…';
 if(!latestTrial)$('trial').textContent='Running benchmark; no new chart yet.';
 try{
   let q=new URLSearchParams();['seed','side','regime','traffic','fault'].forEach(k=>q.set(k,$(k).value));q.set('hc',$('synthetic-hc').value);q.set('greedy',$('synthetic-greedy').value);
   const res=await fetch('/api/v113/simulate?'+q,{cache:'no-store'});
   const x=await res.json();if(!res.ok)throw Error(x.error||'Simulation failed');
   const total=showSimulation(x);
   $('trial-status').textContent=`Benchmark complete; seed chart ${x.runs.v69.seed} updated with ${total} rounds.`;
 }catch(e){$('trial-status').textContent='Benchmark failed: '+e.message;if(!latestTrial)$('trial').textContent='No new result: '+e.message;else $('trial-status').textContent+=' · Keeping the entire previous successful result.';}
 finally{btn.disabled=multi.disabled=$('run-factorial').disabled=false;}
}
function downloadCSV(){
 if(!latestTrial)return;
 const runs=latestTrial.runs,n=runs.v69.trace.length;
 const cols=['seed','side','load_regime','traffic','fault_mode','factorial_mode','round','attempted','greedy','hc'];
 const metrics=['delivered','energy_mj','sensing_coverage','connected_coverage','alive','route_changes_vs_v69','withheld_packets'];
 ARMS.forEach(a=>metrics.forEach(m=>cols.push(`${CSV_NAMES[a]}_${m==='route_changes_vs_v69'?'route_changes_vs_reference':m}`)));
 const lines=[cols.join(',')];
 for(let i=0;i<n;i++){
   const r=runs.v69.trace[i];
   const values=[runs.v69.seed,runs.v69.side,runs.v69.load_regime,runs.v69.traffic,runs.v69.fault_mode,latestTrial.factorial_mode?1:0,r.round,r.attempted,latestTrial.greedy?1:0,latestTrial.hill_climbing?1:0];
   ARMS.forEach(a=>metrics.forEach(m=>values.push(runs[a].trace[i][m])));
   lines.push(values.join(','));
 }
 const blob=new Blob([lines.join('\r\n')+'\r\n'],{type:'text/csv;charset=utf-8'});
 const url=URL.createObjectURL(blob),a=document.createElement('a');
 a.href=url;a.download=`ACO_WSN_benchmark_seed_${runs.v69.seed}_G_${latestTrial.greedy?'ON':'OFF'}_HC_${latestTrial.hill_climbing?'ON':'OFF'}.csv`;
 document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),3000);
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded',init,{once:true});
else init();
