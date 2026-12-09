                                                                                 
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const el = (tag, cls, content) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (content !== undefined && content !== null) n.textContent = String(content);
    return n;
  };
  const fmt = (n, digits=3) => Number(n).toLocaleString('en-US',{maximumFractionDigits:digits});
  const records = [];
  let current = 'v105';

  function renderSummary() {
    const dest=$('diag-kpis');dest.replaceChildren();
    const items=[
      ['Reactive ACO','Comparator','Not scored on 15 gates'],
      [records[0].label,records[0].passed+'/15','Independent validation · HC OFF'],
      [records[1].label,records[1].passed+'/15','Independent validation · HC OFF']
    ];
    for(const [label,value,note] of items){const card=el('article');card.append(el('small','',label),el('strong','',value),el('span','',note));dest.append(card);}
    const cards=$('diag-cards');cards.replaceChildren();
    const baseline=el('article','diag-card');baseline.append(el('span','diag-card-title',ACO_DISPLAY.names.reactive_aco),el('div','diag-card-subtitle','Paired comparator · HC OFF'),el('p','','The comparator is not scored on the 15 gates.'));baseline.style.borderTop='4px solid '+ACO_DISPLAY.colors.reactive_aco;cards.append(baseline);
    records.forEach(r=>{
      const c=el('article','diag-card'+(r.approved?' approved':''));c.style.borderTop='4px solid '+ACO_DISPLAY.colors[ACO_DISPLAY.syntheticKeys[r.id]];
      c.append(el('span','diag-card-title',r.label),el('div','diag-card-subtitle',r.subtitle));
      const t=el('div','diag-scoreline');t.append(el('strong','',r.passed+'/'+r.total),el('span','',r.approved?'All gates passed':'Fail'));
      c.append(t);
      const bar=el('div','diag-progress');const fill=el('i');fill.style.width=String(100*r.passed/r.total)+'%';bar.append(fill);c.append(bar);
      c.append(el('p','',`${r.fault_topologies} faulted networks / ${r.topologies} topology; ${r.route_changes} actual route changes.`));
      cards.append(c);
    });
  }
  function evidenceText(reason){
    if(reason.id==='real_joint_route_updates') return `Confirmed: ${fmt(reason.actual,0)} actual route changes; required minimum ${fmt(reason.threshold,0)}.`;
    if(reason.id==='mean_delivered') return `Confirmed: post-fault delivery difference ${fmt(reason.actual,5)} packets/network versus comparator; requirement ≥ ${fmt(reason.threshold,2)}.`;
    if(reason.id==='total_energy') return `Confirmed: post-fault energy ratio ${fmt(reason.actual,6)}; requirement ≤ ${fmt(reason.threshold,2)}.`;
    return 'Criterion not met in locked selection.json.';
  }
  const baselineName = ACO_DISPLAY.names[ACO_DISPLAY.syntheticKeys.v69];

  function renderBaseline(target) {
    target.replaceChildren();
    const measure = el('div','diag-measure');
    const cards = [
      ['Actual route changes', 'Role', 'Comparator', 'Threshold: 3 changes', 'Not applicable'],
      ['Post-fault delivery (packets/network)', 'Reserve Joint set', fmt(records[0].delivered_reference,4), 'Efficiency set', fmt(records[1].delivered_reference,4)],
      ['Post-fault energy (mJ/network)', 'Reserve Joint set', fmt(records[0].energy_reference,4), 'Efficiency set', fmt(records[1].energy_reference,4)]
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
    intro.append(el('h3','', '1. Reactive ACO — paired comparator'));
    intro.append(el('p','', 'Reactive ACO remains fixed as the comparator on each independent validation seed set. It is not scored on the 15 gates and has no failed-gate list like the two candidates.'));
    const grid = el('div','diag-fail-grid');
    [
      ['Meaning and observed evidence', 'Reactive ACO is the original reference for comparing route changes, delivered packets and energy after faults.'],
      ['How to interpret results', 'A failed candidate did not meet a threshold relative to Reactive ACO on the locked validation set.'],
      ['When to revise the comparator', 'Revise Reactive ACO only if the problem definition changes or a baseline simulation bug is found. If changed, lock and rerun the entire validation.'],
      ['Verification after extension', 'Greedy and Hill Climbing must be reported as new variants, not replacements for original Reactive ACO in this validation view.']
    ].forEach(([h,p])=>{const part=el('div');part.append(el('h4','',h),el('p','',p));grid.append(part);});
    intro.append(grid);
    target.append(intro);
    target.append(el('p','diag-baseline','Reactive ACO is paired on each separate seed set and is not scored on the 15 gates. The other two ACOs have separate validation results (HC OFF).'));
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
      ['Actual route changes', 'Accepted', fmt(data.route_changes,0)+' changes', 'Minimum', fmt(data.min_route_changes,0)+' changes'],
      ['Post-fault delivery (packets/network)', trial, fmt(data.delivered_candidate,4), baselineName, fmt(data.delivered_reference,4)],
      ['Post-fault energy (mJ/network)', trial, fmt(data.energy_candidate,4), baselineName, fmt(data.energy_reference,4)]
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
      target.append(el('p','diag-pass-card',`Pass ${data.passed}/${data.total} criteria in locked synthetic validation. Holdout and physical hardware energy require separate evaluation.`));
      return;
    }
    data.failed.forEach((f,i)=>{
      const card=el('article','diag-fail');card.append(el('h3','',`${i+1}. ${f.name} — failed`),el('p','diag-evidence',evidenceText(f)));
      const grid=el('div','diag-fail-grid');
      [
        ['Meaning and observed evidence',f.observation],
        ['Possible cause (requires verification)',f.possible_cause],
        ['Proposed algorithm change',f.proposal],
        ['Verification after revision',f.verify]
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
      $('diag-selection').textContent = name + ' · Comparator';
      renderBaseline(target);
      updateMatrixHighlight(id);
      return;
    }
    const data = records.find(record => record.id === id);
    $('diag-selection').textContent = name + ' · HC OFF · Passed ' + data.passed + '/' + data.total + ' criteria';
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
    const first=el('th','','Criterion');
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
      const baseline=el('td');baseline.dataset.recordId='v69';baseline.append(el('span','diag-cell neutral','Comparator'));tr.append(baseline);
      records.forEach(r=>{
        const result=r.checks.find(c=>c.id===check.id);
        const td=el('td');td.dataset.recordId = r.id; const tag=el('span','diag-cell '+(result.passed?'good':'bad'),result.passed?'Pass':'Fail');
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
      if(!payload.records || payload.records.length!==3)throw Error('Missing three trial records');
      records.length=0;
      for(const record of payload.records){
        const key=ACO_DISPLAY.syntheticKeys[record.id];
        if(!key) continue;                                                    
        records.push({...record,label:ACO_DISPLAY.names[key]});
      }
      if(records.length!==2)throw Error('Missing results for two candidate ACOs');
      renderSummary();renderSwitch();renderMatrix();show(current);
      status.textContent='Locked selection.json and validation.json loaded. Research results unchanged.';
    }catch(err){status.classList.add('is-error');status.textContent='Unable to read validation data: '+err.message+'. Check CORE/OUTPUT and run START_FOR_ALL.bat.';}
  }
  load();
})();
