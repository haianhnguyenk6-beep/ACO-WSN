                                                                                     
                                                                                 
   
(()=>{
 'use strict';
 const by=id=>document.getElementById(id);
 const KEYS=['reactive_aco','reserve_joint_aco','efficiency_aco'];
 const NAMES=ACO_DISPLAY.names;
 const COLORS=ACO_DISPLAY.colors;
 let latest=null;
 let resultConfig=null;
 const configKeys=['intel-seed','intel-seeds','intel-count','intel-pdr','intel-radius','intel-greedy','intel-hc','intel-legacy'];
 const readConfig=()=>configKeys.map(id=>{const e=by(id);return e.type==='checkbox'?String(e.checked):e.value;});
 function showRunIdentity(){if(!resultConfig)return;const changed=readConfig().some((v,i)=>v!==resultConfig.inputs[i]);by('intel-run-identity').textContent='Lần chạy thành công gần nhất'+ ' · '+resultConfig.text+(changed?' · '+'Đã đổi cấu hình — kết quả đang xem dùng thông số bên dưới.':'');by('intel-run-identity').hidden=false;}

 let busy=false, connectivityReady=false;
 function updateRunButtons(){by('intel-run').disabled=by('intel-factorial').disabled=busy||!connectivityReady;}
 function startOperation(){if(busy)return false;busy=true;updateRunButtons();return true;}
 function endOperation(){busy=false;updateRunButtons();}
 let voltagePoll=null;
 let voltageWasReady=false;
 const pct=x=>Number.isFinite(Number(x))?(Number(x)*100).toFixed(2)+'%':'—';
 const fmt=(x,d=3)=>Number.isFinite(Number(x))?Number(x).toFixed(d):'—';
 function status(s){by('intel-status').textContent=s;}
 async function callJson(url,params){
  const res=await fetch(url,{cache:'no-store',...(params||{})});
  let json={};try{json=await res.json();}catch(err){throw Error('Máy chủ không trả JSON. '+res.status);}
  if(!res.ok)throw Error(json.error||`HTTP ${res.status}`);
  return json;
 }
 async function previewLayout(){
  const target=by('intel-layout');
  try{
    const info=await callJson('/api/intel/layout');
                                                                      
    const W=650,H=505,L=52,T=20,S=13,X=42,Y=32;
    const x=v=>L+Number(v)*S, y=v=>T+(Y-Number(v))*S;
    let svg=`<svg class="intel-mote-map" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="54 vị trí mote thực tế, trục X và Y theo mét">`;
    svg+=`<rect x="${L}" y="${T}" width="${X*S}" height="${Y*S}" rx="5" fill="#f8fbfe" stroke="#b7c9db"/>`;
    for(let i=0;i<=40;i+=5){svg+=`<line x1="${x(i)}" x2="${x(i)}" y1="${y(0)}" y2="${y(Y)}" class="mote-grid"/><text x="${x(i)}" y="${y(0)+21}" class="mote-tick" text-anchor="middle">${i}</text>`;}
    for(let i=0;i<=30;i+=5){svg+=`<line x1="${x(0)}" x2="${x(X)}" y1="${y(i)}" y2="${y(i)}" class="mote-grid"/><text x="${L-10}" y="${y(i)+4}" class="mote-tick" text-anchor="end">${i}</text>`;}
    svg+=`<text x="${L+X*S/2}" y="${H-18}" class="mote-axis" text-anchor="middle">X (m)</text><text x="16" y="${T+Y*S/2}" transform="rotate(-90 16 ${T+Y*S/2})" class="mote-axis" text-anchor="middle">Y (m)</text>`;
    for(const n of info.nodes){const id=Number(n.id),cx=x(n.x),cy=y(n.y);
      svg+=`<g class="mote-point"><title>Mote ${id} · X: ${Number(n.x)} m · Y: ${Number(n.y)} m</title><circle cx="${cx}" cy="${cy}" r="11"/><text x="${cx}" y="${cy}" dy=".35em" text-anchor="middle" class="mote-id">${id}</text></g>`;}
    svg+='</svg>';
    target.innerHTML=`<div class="mote-header"><div><h3>Bản đồ vị trí cảm biến</h3><p>Intel Berkeley Research Lab · Tọa độ quan sát thực tế</p></div><span class="mote-count">${info.nodes.length} mote</span></div><div class="mote-layout"><div class="mote-plot">${svg}</div><div class="mote-info" aria-label="Chú thích bản đồ"><h4>Chú thích</h4><div class="mote-key"><span class="mote-key-dot">1</span><span>Vị trí cảm biến (ID mote)</span></div><dl><div><dt>Hệ tọa độ</dt><dd>X / Y (m)</dd></div><div><dt>Kiểu bố trí</dt><dd>Thực tế, không phải lưới 7×7</dd></div><div><dt>Sink 0</dt><dd>Không công bố tọa độ</dd></div></dl><p class="mote-tip">Di chuột vào một điểm để xem tọa độ. Bấm Chạy ACO để xem tuyến mô phỏng từ PDR.</p></div></div>`;
  }catch(e){target.textContent='Không đọc được bản đồ 54 sensor: '+e.message;}
 }
 async function refresh(){
  try{const s=await callJson('/api/intel/status');
    by('intel-locs').textContent=s.coordinates;
    by('intel-links').textContent=s.connectivity_ready?s.connectivity_records.toLocaleString('vi-VN'):'Chưa tải';
    by('intel-volt').textContent=s.readings_ready?'Đã có':s.voltage_auto?.state==='downloading'?'Đang tải':'Chưa có';
    connectivityReady=Boolean(s.connectivity_ready);updateRunButtons();
    if(busy)return;
    if(s.connectivity_ready)status(`Sẵn sàng OFFLINE: ${s.coordinates} tọa độ, ${s.connectivity_records} liên kết PDR có hướng. ${s.connectivity_mode==='bundled_quantized_measured_pdr'?'PDR đo thực đã được lượng tử hóa 16-bit (sai số ≤0,00000763).':'PDR từ file bên ngoài; cần kiểm tra nguồn.'} ${s.readings_ready?'Đã có điện áp theo ngày.':'Log điện áp sẽ được tải tự động nếu có Internet; nếu lỗi, dùng nút nhập file.'} Bấm Chạy ACO để xem biểu đồ ngay.`);
    else status(`Đã có ${s.coordinates} tọa độ Intel Lab. Chưa có connectivity.txt đầy đủ nên chưa thể chạy benchmark theo PDR thực. Hãy bấm "Tải connectivity.txt" hoặc chép file từ nguồn vào data/intel_lab/. ${s.connectivity_error||''}`);
    if(!s.readings_ready && s.voltage_auto?.state==='downloading')status(`Đang tự tải log điện áp từ ${s.voltage_auto.source||'Intel Berkeley Lab'}: ${(s.voltage_auto.bytes_downloaded/1024/1024).toFixed(1)} MB. Khi tải xong biểu đồ điện áp sẽ xuất hiện. Bạn vẫn có thể sử dụng các tính năng khác.`);
    if(!s.readings_ready && s.voltage_auto?.state==='failed')status('Chưa thể tải dữ liệu điện áp tự động (máy chủ hoặc Internet không truy cập được). Các biểu đồ năng lượng mô hình vẫn hoạt động. Bạn có thể nhập data.txt.gz gốc bằng nút bên dưới.');
  }catch(e){if(!busy)status('Lỗi kiểm tra dữ liệu: '+e.message);}
 }
 async function startVoltageAuto(){
                                                                      
                                                                         
   try{
     const job=await callJson('/api/intel/auto-voltage',{method:'POST'});
     if(job.state==='ready'){voltageWasReady=true;await refresh();await loadVoltage();return;}
     if(job.state==='downloading'){
       if(voltagePoll)clearInterval(voltagePoll);
       voltagePoll=setInterval(async()=>{
         try{
           const s=await callJson('/api/intel/status');
           if(s.readings_ready){
             clearInterval(voltagePoll);voltagePoll=null;
             const newlyLoaded=!voltageWasReady;
             voltageWasReady=true;
             await refresh();
             if(newlyLoaded)await loadVoltage();                                                     
           }else if(s.voltage_auto?.state==='failed'){
             clearInterval(voltagePoll);voltagePoll=null;
             await refresh();
           }else await refresh();
         }catch(e){clearInterval(voltagePoll);voltagePoll=null;if(!busy)status('Không lấy được trạng thái log: '+e.message);}
       },2500);
       await refresh();
     }
   }catch(e){if(!busy)status('Chưa thể tự tải dữ liệu điện áp: '+e.message+'. Bạn có thể nhập data.txt.gz từ máy.');}
 }
 async function getFile(kind,button){
  if(!startOperation())return;
  const before=button.textContent;button.disabled=true;
  status(`Đang tải ${kind==='connectivity'?'bảng PDR có hướng':'file đo điện áp 34 MB'} từ trang chính thức. Yêu cầu Internet và máy chủ MIT hoạt động…`);
  try{const res=await callJson('/api/intel/download?kind='+kind,{method:'POST'});
   status(`Đã tải ${res.name} (${(res.size_bytes/1024).toFixed(0)} KB). SHA256: ${res.sha256.slice(0,16)}…`);
  }catch(e){status('Không tải được: '+e.message+'\nHãy tải thủ công qua liên kết nguồn rồi chép vào data/intel_lab/.');}
  finally{button.disabled=false;button.textContent=before;await refresh();endOperation();}
 }
 const esc=s=>String(s).replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
 const px=(x)=>(34+Number(x)*9.3);
 const py=(y)=>(356-Number(y)*9.3);
 function routeMap(experiment,key){
   const run=experiment.algorithms[key],sources=new Set(run.sources),relay=new Set(run.relay_awake);
   const positions=new Map(experiment.nodes.map(n=>[n.id,n]));
   const sink=experiment.sink_display;
   let svg=`<svg viewBox="0 0 440 400" role="img" aria-label="${esc(NAMES[key])}: tọa độ đo thực, nhánh định tuyến mô phỏng, node sensing và relay standby" xmlns="http://www.w3.org/2000/svg">`;
   svg+='<rect x="34" y="58" width="381" height="298" fill="#f3f8fc" stroke="#c3d3e3" stroke-dasharray="4 3" rx="5"/>';
   for(const [node,parent] of Object.entries(run.parent_routes)){
     const a=positions.get(Number(node)),b=Number(parent)===0?sink:positions.get(Number(parent));
     if(!a||!b)continue;
     svg+=`<line x1="${px(a.x)}" y1="${py(a.y)}" x2="${px(b.x)}" y2="${py(b.y)}" stroke="${COLORS[key]}" opacity=".48" stroke-width="1.65"/>`;
   }
   for(const n of experiment.nodes){
     const active=sources.has(n.id),rely=relay.has(n.id),reachable=Object.prototype.hasOwnProperty.call(run.parent_routes,String(n.id));
     const fill=active?COLORS[key]:rely?'#c69221':reachable?'#8798aa':'#b44a5d';
     svg+=`<circle cx="${px(n.x)}" cy="${py(n.y)}" r="${active?5.1:rely?4.2:3.4}" fill="${fill}" stroke="#ffffff" stroke-width="1.1"><title>Mote ${n.id}: ${active?'đo + phát gói':rely?'chuyển tiếp':'không phát gói'}${!reachable?' · không thấy tuyến Sink theo ngưỡng PDR':''}</title></circle>`;
   }
   svg+=`<rect x="${px(sink.x)-7}" y="${py(sink.y)-7}" width="14" height="14" fill="#eeb247" stroke="#a66b15" stroke-width="2"><title>Sink 0 – tọa độ HIỂN THỊ giả định, không đo thực</title></rect>`;
   svg+='<text x="220" y="25" text-anchor="middle" fill="#334e68" font-size="13">Tọa độ thực (m) · Sink vị trí minh họa</text><text x="35" y="386" font-size="11" fill="#a8b9d0">Nét nối: cây định tuyến ACO chọn · không phải tuyến đo thực</text></svg>';
   return `<article><h3 style="color:${COLORS[key]}">${esc(NAMES[key])}</h3>${svg}<div class="tlegend">● Sensing: ${run.sources.length} · Relay hoạt động: ${run.relay_awake.length} · Có tuyến Sink: ${run.reachable_nodes}/${experiment.nodes.length}</div><div class="tlegend">Coverage: ${pct(run.sensing_coverage)} · Connected: ${pct(run.connected_coverage)} · Năng lượng (mô hình): ${fmt(run.summary.total_energy_mj_model)} mJ</div></article>`;
 }
 function chart(rows,{key,title,unit,maxY=null}){
   if(!rows.length)return '<p class="mini">Chưa có số liệu</p>';
   const W=820,H=372,L=72,R=38,T=52,B=86, iw=W-L-R,ih=H-T-B;
   const values=KEYS.flatMap(a=>rows.map(r=>Number(key(r,a))||0));
   const top=maxY??Math.max(1,...values)*1.07;
   const x=i=>L+(i+.5)*iw/rows.length;
   const y=v=>T+ih-Math.max(0,Math.min(top,Number(v)))*ih/top;
   let svg=`<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${esc(title)}">`;
   svg+=`<text x="${W/2}" y="22" fill="#18354f" font-size="19" font-weight="760" text-anchor="middle">${esc(title)}</text>`;
   for(let j=0;j<=4;j++){const v=top*j/4;svg+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="#d6e0e9" stroke-dasharray="3 5"/><text x="${L-8}" y="${y(v)+4}" font-size="13.5" font-weight="650" fill="#49627c" text-anchor="end">${fmt(v,top<=1?2:1)}</text>`;}
   rows.forEach((r,i)=>svg+=`<text x="${x(i)}" y="${T+ih+18}" transform="rotate(40 ${x(i)} ${T+ih+18})" fill="#526a83" text-anchor="start" font-size="12.5" font-weight="650">${esc(String(r.seed??r.round))}</text>`);
   KEYS.forEach((a,ind)=>{const points=rows.map((r,i)=>`${x(i).toFixed(1)},${y(key(r,a)).toFixed(1)}`).join(' ');
     svg+=`<polyline points="${points}" fill="none" stroke="${COLORS[a]}" stroke-width="${ind===2?3.2:2.4}" ${ind===1?'stroke-dasharray="5 4"':''}/>`;
     rows.forEach((r,i)=>svg+=`<circle cx="${x(i)}" cy="${y(key(r,a))}" r="${ind===2?4.7:3.6}" fill="${COLORS[a]}"><title>${esc(NAMES[a])} · ${r.seed?'Seed '+r.seed:'Vòng '+r.round} · ${fmt(key(r,a),5)} ${esc(unit)}</title></circle>`);
   });
   KEYS.forEach((a,j)=>{const z=[30,245,540][j];svg+=`<line x1="${z}" y1="${H-9}" x2="${z+23}" y2="${H-9}" stroke="${COLORS[a]}" stroke-width="4"/><text x="${z+29}" y="${H-5}" fill="#526a83" font-size="12" class="intel-legend-label">${esc(NAMES[a])}</text>`;});
   return svg+'</svg>';
 }
 function voltageChart(result){
   const series=result?.days||[];
   if(!result?.ready||!series.length)return '<div class="intel-voltage-empty" role="status"><strong>Chưa đọc được log điện áp</strong><p>Không có data.txt.gz hợp lệ trong thư mục Intel Lab. Có thể nhập log gốc bằng nút bên dưới.</p></div>';
   const W=760,H=325,L=82,T=45,B=82,iw=W-L-32,ih=H-T-B;
   const vals=series.map(x=>Number(x.mean_voltage_v));
   const lo=Math.min(...vals)-.07,hi=Math.max(...vals)+.07;
   const x=i=>L+(i/(Math.max(1,series.length-1)))*iw;
   const y=v=>T+ih-(v-lo)/(hi-lo)*ih;
   const path=series.map((r,i)=>(i?'L':'M')+x(i).toFixed(1)+','+y(r.mean_voltage_v).toFixed(1)).join(' ');
   let svg=`<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Điện áp trung bình thực theo ${series.length} ngày đo Intel Lab">`;
   svg+=`<text x="${W/2}" y="25" fill="#17324c" text-anchor="middle" font-size="19" font-weight="760">Điện áp đo thực theo ngày (${series.length} ngày)</text>`;
   for(let i=0;i<=4;i++){let value=lo+(hi-lo)*i/4,yy=y(value);svg+=`<line x1="${L}" x2="${W-30}" y1="${yy}" y2="${yy}" stroke="#d6e0e9" stroke-dasharray="3 5"/><text x="${L-8}" y="${yy+4}" text-anchor="end" fill="#526a83" font-size="13" font-weight="650">${value.toFixed(2)}</text>`;}
   for(let i=0;i<series.length;i+=Math.max(1,Math.ceil(series.length/7))){svg+=`<text x="${x(i)}" y="${T+ih+30}" text-anchor="middle" fill="#526a83" font-size="12" font-weight="650">${esc(series[i].date.slice(5))}</text>`;}
   svg+=`<path d="${path}" fill="none" stroke="#d97b19" stroke-width="4" stroke-linejoin="round"/>`;
   svg+=series.map((r,i)=>`<circle cx="${x(i)}" cy="${y(r.mean_voltage_v)}" r="3.4" fill="#d97b19"><title>${esc(r.date)}: ${r.mean_voltage_v} V, ${r.observed_motes} mote có dữ liệu</title></circle>`).join('');
   svg+=`<text x="${W/2}" y="${H-10}" fill="#526a83" font-size="13" font-weight="650" text-anchor="middle">Ngày đo (tháng-ngày) · mỗi ngày là trung bình các mote có dữ liệu</text></svg>`;
   const minMotes=Math.min(...series.map(r=>r.observed_motes));const maxMotes=Math.max(...series.map(r=>r.observed_motes));
   return svg+`<p class="mini">Đo thực: ${series[0].date} – ${series[series.length-1].date}; mỗi ngày có ${minMotes}–${maxMotes} mote được ghi nhận. Điểm đầu/cuối không nhất thiết có cùng số mote. Không dùng đường điện áp này làm năng lượng (mJ) đo trực tiếp.</p>`;
 }
 async function loadVoltage(){
   const target=by('intel-voltage-chart');if(!target)return;
   try{const report=await callJson('/api/intel/voltage');target.innerHTML=voltageChart(report);}
   catch(e){target.innerHTML=`<p class="mini" role="status">Không đọc được dữ liệu điện áp: ${esc(e.message)}</p>`;}
 }

 function render(){
   if(!latest)return;
   const source=by('intel-coverage-type').value;
   by('intel-seed-chart').innerHTML=chart(latest.by_seed,{key:(r,a)=>r[a][source],unit:'tỷ lệ',maxY:1,title:'Độ bao phủ theo từng seed · Intel Lab (mô hình)'});
   let table='<p class="mini">Chế độ: '+latest.experiment_mode+'</p><table><thead><tr><th>Seed</th><th>Thuật toán</th><th>Sensing</th><th>Connected</th><th>Gói nhận / Nhu cầu</th><th>Năng lượng mô hình mJ</th></tr></thead><tbody>';
   for(const row of latest.by_seed)for(const a of KEYS){const r=row[a];table+=`<tr><td>${row.seed}</td><td>${NAMES[a]}</td><td>${pct(r.mean_sensing_coverage)}</td><td>${pct(r.mean_connected_coverage)}</td><td>${r.delivered_packets}/${r.potential_packets}</td><td>${fmt(r.total_energy_mj_model,4)}</td></tr>`;}
   by('intel-table').innerHTML=table+'</tbody></table>';
   const selected=Number(by('intel-seed-view').value),exp=latest.trials.find(t=>t.seed===selected)||latest.trials[0];
   const hcRows=[];
   for(const a of KEYS){const h=exp.algorithms[a].hill_climbing;if(!h||!h.applied)continue;
     const b=h.before,z=h.after;hcRows.push(`<tr><td>${NAMES[a]}</td><td>${b.sensing_nodes} → ${z.sensing_nodes}</td><td>${b.covered_points} → ${z.covered_points}</td><td>${fmt(b.expected_energy_mj_per_round,4)} → ${fmt(z.expected_energy_mj_per_round,4)}</td><td>${fmt(b.expected_delivered_per_round,3)} → ${fmt(z.expected_delivered_per_round,3)}</td><td>${h.moves.length}</td></tr>`);}
   by('intel-hc-results').innerHTML=hcRows.length?'<table><thead><tr><th>Thuật toán</th><th>Nguồn</th><th>Điểm phủ</th><th>mJ/vòng kỳ vọng</th><th>Gói nhận kỳ vọng/vòng</th><th>Bước cải thiện</th></tr></thead><tbody>'+hcRows.join('')+'</tbody></table>':(latest.hill_climbing?'Hill Climbing bật nhưng không có bước cải thiện được ghi nhận.':'Hill Climbing tắt; '+latest.experiment_mode+'.');
   by('intel-topos').innerHTML=KEYS.map(a=>routeMap(exp,a)).join('');
   const traces=Array.from({length:exp.rounds},(_,i)=>({round:i+1,...Object.fromEntries(KEYS.map(a=>[a,exp.algorithms[a].trace[i]]))}));
   by('intel-delivery-chart').innerHTML=chart(traces,{key:(r,a)=>r[a].delivered,unit:'gói',title:'Gói nhận theo vòng · mô phỏng Monte-Carlo'});
   by('intel-energy-chart').innerHTML=chart(traces,{key:(r,a)=>r[a].energy_mj_model,unit:'mJ',title:'Năng lượng theo vòng · mô hình mJ'});
 }
 async function run(){
                                                                          
                                                             
   if(!connectivityReady||!startOperation())return;
   const q=new URLSearchParams({seed:by('intel-seed').value,seeds:by('intel-seeds').value,count:by('intel-count').value,
    pdr:by('intel-pdr').value,radius:by('intel-radius').value,rounds:'24',greedy:by('intel-legacy').checked?'legacy':(by('intel-greedy').checked?'1':'0'),hc:by('intel-hc').checked?'1':'0'});
   status('Đang chạy ba biến thể ACO trên toàn bộ ma trận PDR thực, các seed được chạy riêng nhưng cùng điều kiện…');
   try{
     const inputs=readConfig();const incoming=await callJson('/api/intel/experiment?'+q);
     if(!Array.isArray(incoming.trials)||incoming.trials.length!==Number(q.get('seeds'))||incoming.trials.some((t,i)=>t.seed!==Number(q.get('seed'))+i||t.dataset?.mote_count!==Number(q.get('count'))||t.rounds!==Number(q.get('rounds'))||KEYS.some(a=>!t.algorithms?.[a]?.summary||t.algorithms[a].trace?.length!==t.rounds)))throw Error('Kết quả thực nghiệm không hợp lệ');
     latest=incoming;resultConfig={inputs,text:`${incoming.experiment_mode} · Seed ${q.get('seed')} · ${q.get('seeds')} seed · ${q.get('count')} mote · PDR ${q.get('pdr')} · R ${q.get('radius')} m · 24 vòng`};showRunIdentity();
     by('intel-seed-view').innerHTML=latest.trials.map(t=>`<option value="${t.seed}">Seed ${t.seed}</option>`).join('');
     by('intel-factorial-output').hidden=true;by('intel-output').hidden=false;by('intel-csv').disabled=false;render();
     const first=latest.trials[0];
     status(`Hoàn thành · ${latest.experiment_mode} · ${latest.trials.length} seed; ${first.dataset.mote_count} mote Intel Lab; ${first.dataset.connectivity_mode==='bundled_quantized_measured_pdr'?'PDR đo thực đóng gói ở độ chính xác 16-bit':'PDR từ file bên ngoài'}; ${first.dataset.voltage_loaded?'có điện áp theo ngày':'chưa có log điện áp'}. Độ bao phủ, gói nhận và mJ là KẾT QUẢ MÔ HÌNH.`);
   }catch(e){status('Không chạy được Intel Lab: '+e.message+'\nKiểm tra connectivity.txt trong data/intel_lab/ hoặc xem hướng dẫn.'+(latest?' Kết quả trước đó vẫn được giữ nguyên.':''));}
   finally{endOperation();}
 }
 async function importReadings(file){
   if(!file)return;
   if(!file.name.toLowerCase().endsWith('.gz')){
     status('Vui lòng chọn đúng file data.txt.gz của Intel Berkeley Lab.');return;
   }
   if(!startOperation())return;
   const btn=by('intel-import-readings');
   const old=btn.textContent;btn.disabled=true;
   status('Đang kiểm tra và nhập data.txt.gz từ máy của bạn. Không cần Internet…');
   try{
     if(file.size>50_000_000)throw Error('File vượt giới hạn 50 MB');
     const resp=await callJson('/api/intel/import-readings',{method:'POST',headers:{'Content-Type':'application/gzip'},body:file});
     await refresh();
     await loadVoltage();
     status(`Đã nhập file điện áp (${(resp.size_bytes/1024/1024).toFixed(1)} MB) từ máy bạn. Đã cập nhật biểu đồ điện áp đo thực. Hãy xác minh nguồn file trước khi dùng trong báo cáo.`);
   }catch(e){status('Không nhập được log điện áp: '+e.message+'. Kết quả mô phỏng cũ vẫn được giữ nguyên.');}
   finally{btn.disabled=false;btn.textContent=old;by('intel-readings-file').value='';endOperation();}
 }
 function exportCSV(){
   if(!latest)return;
   const cols=['seed','algorithm','mote_count','pdr_threshold','sensing_radius_m','rounds','voltage_loaded','measured_voltage_dates','mean_sensing_coverage','mean_connected_coverage','delivered_packets','potential_packets','total_energy_mj_model','sensing_nodes','awake_nodes','pdr_source_sha256','experiment_mode','greedy_applied','hill_climbing_enabled','hill_climbing_moves'];
   const lines=[cols.join(',')];
   for(const x of latest.trials){for(const a of KEYS){const z=x.algorithms[a].summary;
     lines.push([x.seed,NAMES[a],x.dataset.mote_count,x.dataset.pdr_threshold,x.dataset.sensing_radius_m,x.rounds,x.dataset.voltage_loaded,x.dataset.measured_voltage_dates,
      z.mean_sensing_coverage,z.mean_connected_coverage,z.delivered_packets,z.potential_packets,z.total_energy_mj_model,
      z.sensing_nodes,z.awake_nodes,x.dataset.connectivity_sha256,x.experiment_mode,x.algorithms[a].greedy_applied,x.hill_climbing,x.algorithms[a].hill_climbing.moves.length].join(','));}}
   const blob=new Blob(['\uFEFF'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob);
   const a=document.createElement('a');a.href=url;a.download='Intel_Lab_ACO_seed_benchmark_'+latest.experiment_mode.replace(/[^a-zA-Z0-9]+/g,'_')+'.csv';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),2500);
 }

 let factorialResult=null;
 async function runFactorial(){
   if(!connectivityReady||!startOperation())return;
   const q=new URLSearchParams({seed:by('intel-seed').value,seeds:by('intel-seeds').value,count:by('intel-count').value,pdr:by('intel-pdr').value,radius:by('intel-radius').value,rounds:'24'});
   status('Đang chạy 12 cấu hình trên cùng các seed…');
   try{const inputs=readConfig();const result=await callJson('/api/intel/factorial?'+q);
     const expectedSeeds=Number(q.get('seeds')),firstSeed=Number(q.get('seed'));
     if(!Array.isArray(result.rows)||result.rows.length!==12*expectedSeeds||result.count!==Number(q.get('count'))||result.seeds!==expectedSeeds||result.rounds!==Number(q.get('rounds'))||result.pdr!==Number(q.get('pdr'))||result.radius!==Number(q.get('radius')))throw Error('Kết quả đối chứng không hợp lệ');
     const seen=new Set();for(const r of result.rows){
       const key=[r.seed,r.key,r.greedy,r.hill_climbing].join('|');
       if(r.mode!==('ACO'+(r.greedy?' + Greedy':'')+(r.hill_climbing?' + Hill Climbing':''))||seen.has(key)||!Number.isInteger(r.seed)||r.seed<firstSeed||r.seed>=firstSeed+expectedSeeds||!KEYS.includes(r.key)||typeof r.greedy!=='boolean'||typeof r.hill_climbing!=='boolean'||!['mean_connected_coverage','mean_delivery_over_potential','total_energy_mj_model','sensing_nodes','hc_moves'].every(k=>typeof r[k]==='number'&&Number.isFinite(r[k])))throw Error('Dòng đối chứng không hợp lệ hoặc bị trùng');
       seen.add(key);
     }
     const groups=new Map();for(const r of result.rows){const key=r.key+'|'+r.mode;if(!groups.has(key))groups.set(key,[]);groups.get(key).push(r);}
     const mean=(xs,k)=>xs.reduce((n,r)=>n+r[k],0)/xs.length;
     let html='<p class="mini">'+'Seed '+result.rows[0].seed+'–'+(result.rows[0].seed+result.seeds-1)+' · '+result.count+' mote · '+result.seeds+' seed · '+result.rounds+' vòng · PDR '+result.pdr+' · R '+result.radius+' m</p><table><thead><tr><th>Thuật toán</th><th>Chế độ</th><th>Connected coverage</th><th>Gói nhận / nhu cầu</th><th>Năng lượng (mJ)</th><th>Tiết kiệm so ACO thuần</th><th>Nguồn</th><th>Bước HC</th></tr></thead><tbody>';
     for(const key of KEYS){const base=mean(groups.get(key+'|ACO'),'total_energy_mj_model');for(const mode of ['ACO','ACO + Greedy','ACO + Hill Climbing','ACO + Greedy + Hill Climbing']){const xs=groups.get(key+'|'+mode),e=mean(xs,'total_energy_mj_model');html+=`<tr><td>${NAMES[key]}</td><td>${mode}</td><td>${pct(mean(xs,'mean_connected_coverage'))}</td><td>${pct(mean(xs,'mean_delivery_over_potential'))}</td><td>${fmt(e,4)}</td><td>${base>0?fmt(100*(base-e)/base,2)+'%':'—'}</td><td>${fmt(mean(xs,'sensing_nodes'),2)}</td><td>${fmt(mean(xs,'hc_moves'),2)}</td></tr>`;}}
     by('intel-factorial-table').innerHTML=html+'</tbody></table>';factorialResult=result;resultConfig={inputs,text:`12 cấu hình · Seed ${q.get('seed')} · ${q.get('seeds')} seed · ${result.count} mote · PDR ${result.pdr} · R ${result.radius} m · 24 vòng`};showRunIdentity();by('intel-output').hidden=true;by('intel-csv').disabled=true;by('intel-factorial-output').hidden=false;status('Hoàn thành 12 cấu hình × '+result.seeds+' seed.');
   }catch(e){status('Không chạy được đối chứng: '+e.message+(!by('intel-factorial-output').hidden||!by('intel-output').hidden?' · Kết quả trước đó được giữ nguyên.':'') );}finally{endOperation();}
 }
 function exportFactorial(){if(!factorialResult)return;const rows=factorialResult.rows.map(r=>({...r,mote_count:factorialResult.count,pdr_threshold:factorialResult.pdr,sensing_radius_m:factorialResult.radius,rounds:factorialResult.rounds})),cols=Object.keys(rows[0]);const quote=v=>'"'+String(v).replace(/"/g,'""')+'"';const csv='\uFEFF'+[cols,...rows.map(r=>cols.map(k=>r[k]))].map(row=>row.map(quote).join(',')).join('\r\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='Intel_ACO_2x2.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
 function init(){
   if(!by('intel-real-dataset'))return;
   by('intel-download').addEventListener('click',()=>getFile('connectivity',by('intel-download')));
   by('intel-download-readings').addEventListener('click',()=>getFile('readings',by('intel-download-readings')));
   by('intel-import-readings').addEventListener('click',()=>by('intel-readings-file').click());
   by('intel-readings-file').addEventListener('change',e=>importReadings(e.target.files?.[0]));
   by('intel-fetch-voltage').addEventListener('click',async()=>{await getFile('readings',by('intel-fetch-voltage'));await loadVoltage();});
   by('intel-run').addEventListener('click',run);by('intel-factorial').addEventListener('click',runFactorial);by('intel-factorial-csv').addEventListener('click',exportFactorial);by('intel-legacy').addEventListener('change',()=>{const legacy=by('intel-legacy').checked;for(const id of ['intel-greedy','intel-hc']){by(id).disabled=legacy;if(legacy)by(id).checked=false;}});
   by('intel-csv').addEventListener('click',exportCSV);
   by('intel-seed-view').addEventListener('change',render);
   by('intel-coverage-type').addEventListener('change',render);
   for(const id of configKeys)by(id).addEventListener('change',showRunIdentity);updateRunButtons();refresh();previewLayout();loadVoltage();startVoltageAuto();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();
