(() => {
'use strict';
const get=id=>document.getElementById(id);
const C='#146fc4';
let model=null,idx=0,busy=false;
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=n=>Number(n).toLocaleString('vi-VN',{maximumFractionDigits:4});
const status=(str)=>get('step-status').textContent=str;
const MSG_INVALID="Dữ liệu ACO thiếu hoặc không nhất quán; giữ kết quả hợp lệ trước đó.";
const LABEL_RUN="Lần chạy thành công gần nhất";
const LABEL_POLICY="Chính sách gốc · HC OFF";
const LABEL_STALE="Đã đổi cấu hình — hãy chạy lại";
const finite=n=>typeof n==='number'&&Number.isFinite(n);
const integer=n=>finite(n)&&Number.isInteger(n);
const ratio=n=>finite(n)&&n>=0&&n<=1;
const names={reactive_aco:'Reactive ACO',reserve_joint_aco:'Causal Reserve Joint ACO',efficiency_aco:'Causal Efficiency ACO'};
function validate(data,q){
 const fail=()=>{throw Error(MSG_INVALID)};
 if(!data||data.seed!==q.seed||data.count!==q.count||data.min_pdr!==q.pdr||data.mode!==q.mode||data.label!==names[q.mode]||data.radius_m!==4||data.iterations!==6||data.ants_per_iteration!==9||data.evaluations!==54)fail();
 if(!Array.isArray(data.nodes)||data.nodes.length!==q.count||!data.sink||data.sink.id!==0||!finite(data.sink.x)||!finite(data.sink.y)||typeof data.voltage_source!=='string')fail();
 const ids=new Set(data.nodes.map(n=>n&&n.id));
 if(ids.size!==q.count||data.nodes.some(n=>!n||!integer(n.id)||n.id<1||n.id>q.count||!finite(n.x)||!finite(n.y)))fail();
 if(!Array.isArray(data.steps)||data.steps.length!==6||!Array.isArray(data.final_sources)||new Set(data.final_sources).size!==data.final_sources.length||!ratio(data.final_sensing_coverage)||!ratio(data.final_connected_coverage)||data.final_connected_coverage>data.final_sensing_coverage+1e-6)fail();
 let previous=Infinity;
 for(const [i,t] of data.steps.entries()){
  if(!t||t.iteration!==i+1||t.ants_examined!==9*(i+1)||!finite(t.best_score)||!finite(t.iteration_best_score)||t.best_score>previous+1e-5||t.best_score>t.iteration_best_score+1e-5||!integer(t.connected)||!t.parent_routes||typeof t.parent_routes!=='object'||Array.isArray(t.parent_routes)||!Array.isArray(t.pheromone_top))fail();
  previous=t.best_score;
  const entries=Object.entries(t.parent_routes);
  if(t.connected!==entries.length||entries.some(([u,v])=>String(+u)!==u||!ids.has(+u)||!(v===0||ids.has(v))))fail();
  for(const [u] of entries){let x=+u;const seen=new Set();while(x!==0){if(seen.has(x)||!Object.prototype.hasOwnProperty.call(t.parent_routes,x))fail();seen.add(x);x=t.parent_routes[x];}}
  if(t.pheromone_top.some(e=>!e||!ids.has(e.from)||!(e.to===0||ids.has(e.to))||!finite(e.tau)||e.tau<0||typeof e.selected!=='boolean'))fail();
 }
 if(data.final_sources.some(n=>!ids.has(n)||!Object.prototype.hasOwnProperty.call(data.steps[5].parent_routes,n)))fail();
 return data;
}
function requestConfig(){return {seed:Number(get('step-seed').value),count:Number(get('step-count').value),pdr:Number(get('step-pdr').value),mode:get('step-algorithm').value};}
function updateRunLabel(){
 if(!model)return;
 const q=requestConfig(), changed=!get('step-seed').value.trim()||q.seed!==model.seed||q.count!==model.count||q.pdr!==model.min_pdr||q.mode!==model.mode;
 get('step-run-config').textContent=LABEL_RUN+' · '+model.label+' · Seed '+model.seed+' · '+model.count+' mote · PDR '+fmt(model.min_pdr)+' · '+LABEL_POLICY+(changed?' · '+LABEL_STALE:'');
}
function mapSVG(step,showFinal){
 const coords=new Map(model.nodes.map(n=>[n.id,n])); coords.set(0,model.sink);
 const xs=model.nodes.map(n=>n.x),ys=model.nodes.map(n=>n.y);
 const minx=Math.min(...xs)-1,maxx=Math.max(...xs)+1,miny=Math.min(...ys)-1,maxy=Math.max(...ys)+1;
 const X=x=>35+630*(x-minx)/Math.max(1,maxx-minx),Y=y=>350-315*(y-miny)/Math.max(1,maxy-miny);
 const selected=new Set(model.final_sources);
 let s='<svg role="img" aria-label="Bản đồ cây parent thực tế và các sensor đã nối tới Sink" viewBox="0 0 700 395" xmlns="http://www.w3.org/2000/svg">';
 s+='<rect x="15" y="15" width="670" height="360" rx="12" fill="#f4f8fd" stroke="#dce5ee"/>';
 for(const [u,v] of Object.entries(step.parent_routes)){
  const a=coords.get(+u),b=coords.get(+v);if(!a||!b)continue;
  s+=`<line x1="${X(a.x)}" y1="${Y(a.y)}" x2="${X(b.x)}" y2="${Y(b.y)}" stroke="${C}" stroke-width="1.8" opacity=".48"><title>${u} → ${v}</title></line>`;
 }
 for(const n of model.nodes){const active=showFinal&&selected.has(n.id);s+=`<circle cx="${X(n.x)}" cy="${Y(n.y)}" r="${active?5:4}" fill="${active?'#0f9f8f':'#8aa6bf'}" stroke="white" stroke-width="1"><title>Sensor ${n.id}${active?' · nguồn hoạt động cuối cùng':''}</title></circle>`;}
 const sink=model.sink;s+=`<circle cx="${X(sink.x)}" cy="${Y(sink.y)}" r="9" fill="#eeb247" stroke="#ac7010" stroke-width="2"><title>Sink 0 — vị trí hiển thị minh họa</title></circle>`;
 s+='<text x="30" y="390" font-size="11" fill="#55687e">Cam: Sink minh họa · Xanh ngọc: sensor nguồn chọn ở bước cuối · Đường xanh: tuyến parent</text></svg>';
 return s;
}
function scoreSVG(){const steps=model.steps,w=670,h=265,L=105,R=22,T=25,B=45;
 const vals=steps.flatMap(s=>[s.best_score,s.iteration_best_score]),mn=Math.min(...vals),mx=Math.max(...vals);const delta=Math.max(.1,mx-mn),low=mn-delta*.2,high=mx+delta*.2;
 const X=i=>L+i*(w-L-R)/Math.max(1,steps.length-1),Y=v=>T+(high-v)*(h-T-B)/(high-low);
 let s=`<svg role="img" aria-label="Điểm mục tiêu tốt nhất qua sáu iteration" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}">`;
 for(let i=0;i<4;i++){const y=T+(h-T-B)*i/3;const value=high-(high-low)*i/3;s+=`<line x1="${L}" x2="${w-R}" y1="${y}" y2="${y}" stroke="#dbe6f2" stroke-dasharray="4 4"/><text x="${L-9}" y="${y+4}" text-anchor="end" font-size="13" fill="#40536e">${fmt(value)}</text>`;}
 s+=`<text x="12" y="15" fill="#40536e" font-size="14">F</text><polyline points="${steps.map((v,i)=>`${X(i)},${Y(v.iteration_best_score)}`).join(' ')}" fill="none" stroke="#64748b" stroke-width="2" stroke-dasharray="6 5"/><polyline points="${steps.map((v,i)=>`${X(i)},${Y(v.best_score)}`).join(' ')}" fill="none" stroke="${C}" stroke-width="3"/>`;
 steps.forEach((v,i)=>{s+=`<circle cx="${X(i)}" cy="${Y(v.best_score)}" r="${i===idx?7:4}" fill="${i===idx?'#e5a12e':C}"><title>F = ${fmt(v.best_score)}; iteration F = ${fmt(v.iteration_best_score)}</title></circle><text text-anchor="middle" x="${X(i)}" y="${h-8}" fill="#5d718a" font-size="12">${i+1}</text>`;});
 return s+'</svg>';
}
function draw(){if(!model)return;
 const step=model.steps[idx];updateRunLabel();get('step-slider').value=idx+1;get('step-counter').textContent=`${idx+1} / ${model.steps.length}`;
 get('step-prev').disabled=idx===0;get('step-next').disabled=idx===model.steps.length-1;
 get('step-kpis').innerHTML=`<div><small>Lượt tối ưu</small><strong>${step.iteration} / 6</strong><span>9 cây ứng viên / lượt</span></div><div><small>Số cây đã xét</small><strong>${step.ants_examined}</strong><span>Tổng 54 cây</span></div><div><small>F tốt nhất tích lũy</small><strong>${fmt(step.best_score)}</strong><span>F của lượt: ${fmt(step.iteration_best_score)}</span></div><div><small>Mote có tuyến Sink</small><strong>${step.connected} / ${model.count}</strong><span>Không tạo chu trình</span></div>`;
 get('step-map').innerHTML=mapSVG(step,idx===model.steps.length-1);
 get('step-score-chart').innerHTML=scoreSVG();
 get('step-score-values').innerHTML=`<table><thead><tr><th>Lượt</th><th>F trong lượt</th><th>F tích lũy</th></tr></thead><tbody>${model.steps.map(t=>`<tr><td>${t.iteration}</td><td>${fmt(t.iteration_best_score)}</td><td>${fmt(t.best_score)}</td></tr>`).join('')}</tbody></table>`;
 get('step-edges').innerHTML=`<table><thead><tr><th>Cạnh</th><th>τ sau cập nhật</th><th>Trong cây tốt nhất?</th></tr></thead><tbody>${step.pheromone_top.map(e=>`<tr><td>${e.from} → ${e.to}</td><td>${fmt(e.tau)}</td><td>${e.selected?'Có':'Không'}</td></tr>`).join('')}</tbody></table>`;
 get('step-summary').textContent=`Điện áp: ${model.voltage_source}. Bước ${idx+1}: đánh giá 9 ứng viên, giữ nghiệm có F thấp nhất; pheromone bay hơi rồi cộng 1,3 vào các cạnh của nghiệm tốt nhất trong lượt. ${idx===model.steps.length-1?`Kết quả cuối: sensing coverage mô hình ${fmt(model.final_sensing_coverage*100)}%, connected coverage mô hình ${fmt(model.final_connected_coverage*100)}%.`:''} Không diễn giải thành ACO tái định tuyến qua từng vòng dữ liệu.`;
}
get('step-run').addEventListener('click',async()=>{
 if(busy)return;
 const {seed,count,pdr,mode}=requestConfig();
 if(!get('step-seed').value.trim()||!Number.isInteger(seed)||seed<0||seed>999999){status('Seed phải là số nguyên từ 0 đến 999999.');return;}
 busy=true;get('step-run').disabled=true;status('Đang chạy và đối chiếu với thuật toán gốc…');
 try{
  const q=new URLSearchParams({seed,count,pdr,mode});const response=await fetch('/api/research/aco_steps?'+q,{cache:'no-store'});
  const data=await response.json();if(!response.ok)throw Error(data.error||'Lỗi dữ liệu');
  validate(data,{seed,count,pdr,mode});model=data;idx=0;get('step-results').hidden=false;draw();status(`${data.label} · Chính sách gốc · HC OFF · Đã tính ${data.evaluations} cây, kiểm chứng khớp với optimize_routing().`);
 }catch(e){status('Lỗi: '+e.message);}finally{busy=false;get('step-run').disabled=false;updateRunLabel();}
});
get('step-prev').addEventListener('click',()=>{if(!model)return;idx=Math.max(0,idx-1);draw()});
get('step-next').addEventListener('click',()=>{if(!model)return;idx=Math.min(model.steps.length-1,idx+1);draw()});
get('step-slider').addEventListener('input',e=>{if(!model||!Number.isInteger(Number(e.target.value)))return;idx=Math.max(0,Math.min(model.steps.length-1,Number(e.target.value)-1));draw()});
for(const id of ['step-seed','step-count','step-pdr','step-algorithm'])get(id).addEventListener('input',updateRunLabel);
})();
