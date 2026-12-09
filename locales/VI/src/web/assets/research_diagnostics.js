                                                                                 
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const el = (tag, cls, content) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (content !== undefined && content !== null) n.textContent = String(content);
    return n;
  };
  const fmt = (n, digits=3) => Number(n).toLocaleString('vi-VN',{maximumFractionDigits:digits});
  const records = [];
  let current = 'v105';

  function renderSummary() {
    const dest=$('diag-kpis');dest.replaceChildren();
    const items=[
      ['Reactive ACO','Đối chứng','Không chấm 15 điều kiện'],
      [records[0].label,records[0].passed+'/15','Validation độc lập · HC OFF'],
      [records[1].label,records[1].passed+'/15','Validation độc lập · HC OFF']
    ];
    for(const [label,value,note] of items){const card=el('article');card.append(el('small','',label),el('strong','',value),el('span','',note));dest.append(card);}
    const cards=$('diag-cards');cards.replaceChildren();
    const baseline=el('article','diag-card');baseline.append(el('span','diag-card-title',ACO_DISPLAY.names.reactive_aco),el('div','diag-card-subtitle','Mốc đối chứng ghép cặp · HC OFF'),el('p','','Không chấm 15 điều kiện cho đối chứng.'));baseline.style.borderTop='4px solid '+ACO_DISPLAY.colors.reactive_aco;cards.append(baseline);
    records.forEach(r=>{
      const c=el('article','diag-card'+(r.approved?' approved':''));c.style.borderTop='4px solid '+ACO_DISPLAY.colors[ACO_DISPLAY.syntheticKeys[r.id]];
      c.append(el('span','diag-card-title',r.label),el('div','diag-card-subtitle',r.subtitle));
      const t=el('div','diag-scoreline');t.append(el('strong','',r.passed+'/'+r.total),el('span','',r.approved?'Đạt toàn bộ':'Chưa đạt'));
      c.append(t);
      const bar=el('div','diag-progress');const fill=el('i');fill.style.width=String(100*r.passed/r.total)+'%';bar.append(fill);c.append(bar);
      c.append(el('p','',`${r.fault_topologies} mạng có lỗi / ${r.topologies} topology; ${r.route_changes} lần đổi tuyến thực.`));
      cards.append(c);
    });
  }
  function evidenceText(reason){
    if(reason.id==='real_joint_route_updates') return `Đã xác nhận: ${fmt(reason.actual,0)} lần đổi tuyến thực; yêu cầu tối thiểu ${fmt(reason.threshold,0)}.`;
    if(reason.id==='mean_delivered') return `Đã xác nhận: chênh lệch gói nhận sau lỗi ${fmt(reason.actual,5)} gói/mạng so với đối chứng; yêu cầu ≥ ${fmt(reason.threshold,2)}.`;
    if(reason.id==='total_energy') return `Đã xác nhận: tỷ số năng lượng sau lỗi ${fmt(reason.actual,6)}; yêu cầu ≤ ${fmt(reason.threshold,2)}.`;
    return 'Tiêu chí chưa đạt trong bộ selection.json đã khóa.';
  }
  const baselineName = ACO_DISPLAY.names[ACO_DISPLAY.syntheticKeys.v69];

  function renderBaseline(target) {
    target.replaceChildren();
    const measure = el('div','diag-measure');
    const cards = [
      ['Đổi tuyến thực', 'Vai trò', 'Đối chứng', 'Ngưỡng 3 lần', 'Không áp dụng'],
      ['Gói nhận sau lỗi (gói/mạng)', 'Tập Reserve Joint', fmt(records[0].delivered_reference,4), 'Tập Efficiency', fmt(records[1].delivered_reference,4)],
      ['Năng lượng sau lỗi (mJ/mạng)', 'Tập Reserve Joint', fmt(records[0].energy_reference,4), 'Tập Efficiency', fmt(records[1].energy_reference,4)]
    ];
    for (const [title, first, value, second, reference] of cards) {
      const card = el('article');
      const values = el('dl');
      values.append(el('dt','',first),el('dd','',value),el('dt','',second),el('dd','',reference));
      card.append(el('h4','',title), values);
      measure.append(card);
    }
    target.append(measure);
    const intro = el('article','diag-info-card');
    intro.append(el('h3','', '1. Reactive ACO — mốc đối chứng ghép cặp'));
    intro.append(el('p','', 'Reactive ACO được giữ cố định làm chuẩn đối chiếu cho từng tập seed validation độc lập. Thuật toán này không bị chấm 15/15, vì vậy không có danh sách “tiêu chí trượt” như hai ứng viên còn lại.'));
    const grid = el('div','diag-fail-grid');
    [
      ['Ý nghĩa và biểu hiện', 'Reactive ACO đại diện cho lời giải gốc để so sánh số lần đổi tuyến, gói nhận và năng lượng sau lỗi mạng.'],
      ['Nguyên tắc đọc kết quả', 'Khi một ứng viên “chưa đạt”, cần hiểu là chưa vượt qua ngưỡng so với chính Reactive ACO trên bộ kiểm chứng đã khóa.'],
      ['Khi nào cần sửa đối chứng', 'Chỉ sửa Reactive ACO khi thay đổi định nghĩa bài toán hoặc phát hiện lỗi mô phỏng nền. Nếu sửa, toàn bộ validation phải khóa và chạy lại từ đầu.'],
      ['Kiểm tra lại sau mở rộng', 'Các mở rộng như Greedy hoặc Hill Climbing phải được báo cáo là biến thể mới, không thay Reactive ACO gốc trong trang kiểm chứng này.']
    ].forEach(([h,p])=>{const part=el('div');part.append(el('h4','',h),el('p','',p));grid.append(part);});
    intro.append(grid);
    target.append(intro);
    target.append(el('p','diag-baseline','Reactive ACO là đối chứng ghép cặp trên từng tập seed riêng; không phải ứng viên bị chấm 15 điều kiện. Hai ACO còn lại có kết quả kiểm chứng riêng (HC OFF).'));
  }

  function updateMatrixHighlight(id) {
    const table = $('diag-matrix');
    if (!table) return;
    table.querySelectorAll('[data-record-id]').forEach(cell => cell.classList.remove('active-col'));
    table.querySelectorAll('[data-record-id="'+id+'"]').forEach(cell => cell.classList.add('active-col'));
  }

  function renderRecord(target, data) {
    target.replaceChildren();
    const trial = data.label;
    const metrics = [
      ['Đổi tuyến thực', 'Đã đổi', fmt(data.route_changes,0)+' lần', 'Tối thiểu', fmt(data.min_route_changes,0)+' lần'],
      ['Gói nhận sau lỗi (gói/mạng)', trial, fmt(data.delivered_candidate,4), baselineName, fmt(data.delivered_reference,4)],
      ['Năng lượng sau lỗi (mJ/mạng)', trial, fmt(data.energy_candidate,4), baselineName, fmt(data.energy_reference,4)]
    ];
    const meter = el('div','diag-measure');
    for (const [title, first, value, second, reference] of metrics) {
      const card = el('article');
      const values = el('dl');
      values.append(el('dt','',first),el('dd','',value),el('dt','',second),el('dd','',reference));
      card.append(el('h4','',title), values);
      meter.append(card);
    }
    target.append(meter);
    if (!data.failed.length) {
      target.append(el('p','diag-pass-card',`Đạt ${data.passed}/${data.total} điều kiện trên bộ validation mô phỏng đã khóa. Kết quả holdout và năng lượng phần cứng cần được đánh giá riêng.`));
      return;
    }
    data.failed.forEach((f,i)=>{
      const card=el('article','diag-fail');card.append(el('h3','',`${i+1}. ${f.name} — chưa đạt`),el('p','diag-evidence',evidenceText(f)));
      const grid=el('div','diag-fail-grid');
      [
        ['Ý nghĩa và biểu hiện',f.observation],
        ['Nguyên nhân có thể (cần xác minh)',f.possible_cause],
        ['Đề xuất thay đổi thuật toán',f.proposal],
        ['Kiểm tra lại sau sửa',f.verify]
      ].forEach(([h,p])=>{const part=el('div');part.append(el('h4','',h),el('p','',p));grid.append(part);});
      card.append(grid);target.append(card);
    });
  }
  function show(id) {
    current = id;
    $('diag-switch').style.setProperty('--selected-aco',ACO_DISPLAY.colors[ACO_DISPLAY.syntheticKeys[id]]);
    $('diag-matrix').style.setProperty('--selected-aco',ACO_DISPLAY.colors[ACO_DISPLAY.syntheticKeys[id]]);
    const target = $('diag-details');
    const name = ACO_DISPLAY.names[ACO_DISPLAY.syntheticKeys[id]];
    for (const button of $('diag-switch').children) {
      button.setAttribute('aria-pressed', String(button.dataset.id === id));
    }
    if (id === 'v69') {
      $('diag-selection').textContent = name + ' · Mốc đối chứng';
      renderBaseline(target);
      updateMatrixHighlight(id);
      return;
    }
    const data = records.find(record => record.id === id);
    $('diag-selection').textContent = name + ' · HC OFF · Đạt ' + data.passed + '/' + data.total + ' điều kiện';
    renderRecord(target,data);
    updateMatrixHighlight(id);
  }

  function renderSwitch() {
    const group = $('diag-switch');
    group.replaceChildren();
    for (const [id, key] of Object.entries(ACO_DISPLAY.syntheticKeys)) {
      const button = el('button','subtle-btn',ACO_DISPLAY.names[key]);
      button.type = 'button';
      button.dataset.id = id;
      button.style.setProperty('--aco-color',ACO_DISPLAY.colors[key]);
      button.setAttribute('aria-controls','diag-details diag-matrix');
      button.addEventListener('click', () => show(id));
      group.append(button);
    }
  }
  function renderMatrix(){
    const table=$('diag-matrix');
    const header=table.tHead.rows[0];
    const first=el('th','','Điều kiện');
    first.scope='col';
    header.replaceChildren(first);
    const baseline=el('th','','Reactive ACO');baseline.scope='col';baseline.dataset.recordId='v69';header.append(baseline);
    records.forEach(record=>{
      const th=el('th','',record.label);
      th.scope='col';
      th.dataset.recordId = record.id;
      header.append(th);
    });
    const tbody=table.tBodies[0];
    tbody.replaceChildren();
    records[0].checks.forEach(check=>{
      const tr=el('tr');const first=el('td');first.append(el('strong','',check.name),el('small','',check.meaning));tr.append(first);
      const baseline=el('td');baseline.dataset.recordId='v69';baseline.append(el('span','diag-cell neutral','Đối chứng'));tr.append(baseline);
      records.forEach(r=>{
        const result=r.checks.find(c=>c.id===check.id);
        const td=el('td');td.dataset.recordId = r.id; const tag=el('span','diag-cell '+(result.passed?'good':'bad'),result.passed?'Đạt':'Chưa đạt');
        tag.setAttribute('aria-label',r.label+': '+tag.textContent);td.append(tag);tr.append(td);
      });tbody.append(tr);
    });
  }
  async function load(){
    const status=$('diag-status');
    try{
      const resp=await fetch('/api/research/diagnostics',{cache:'no-store'});
      if(!resp.ok)throw Error('HTTP '+resp.status);
      const payload=await resp.json();
      if(!payload.records || payload.records.length!==3)throw Error('Thiếu dữ liệu ba lần thử');
      records.length=0;
      for(const record of payload.records){
        const key=ACO_DISPLAY.syntheticKeys[record.id];
        if(!key) continue;                                                    
        records.push({...record,label:ACO_DISPLAY.names[key]});
      }
      if(records.length!==2)throw Error('Thiếu kết quả hai ứng viên ACO');
      renderSummary();renderSwitch();renderMatrix();show(current);
      status.textContent='Đã đọc selection.json và validation.json đã khóa. Không thay đổi kết quả nghiên cứu.';
    }catch(err){status.classList.add('is-error');status.textContent='Không đọc được bộ kiểm chứng: '+err.message+'. Hãy kiểm tra CORE/OUTPUT và chạy START_FOR_ALL.bat.';}
  }
  load();
})();
