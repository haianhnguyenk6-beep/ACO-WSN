const fs=require('fs'),vm=require('vm'),assert=require('assert');
const clone=x=>JSON.parse(JSON.stringify(x));
(async()=>{for(const lang of [process.argv[2]||'EN']){
 const root=require('path').resolve(__dirname,'..'), valid=JSON.parse(fs.readFileSync(require('path').join(__dirname,'aco_steps_fixture.json'),'utf8'));
 const els=new Map(); const get=id=>{if(!els.has(id))els.set(id,{value:'',hidden:true,disabled:false,textContent:'',innerHTML:'',events:{},addEventListener(t,f){this.events[t]=f}});return els.get(id)};
 for(const [id,val] of Object.entries({'step-seed':'44053','step-count':'48','step-pdr':'0.12','step-algorithm':'reserve_joint_aco'}))get(id).value=val;
 let data=valid,calls=0;
 vm.runInNewContext(fs.readFileSync(root+'/assets/research_steps.js','utf8'),{document:{getElementById:get},URLSearchParams,fetch:async()=>{calls++;return {ok:true,json:async()=>data}},console});
 const run=()=>get('step-run').events.click();
 get('step-next').events.click(); await Promise.all([run(),run()]);assert.equal(calls,1);assert.equal(get('step-results').hidden,false);assert.match(get('step-run-config').textContent,/44053/);assert.match(get('step-score-chart').innerHTML,/text-anchor="end"/);assert.match(get('step-score-chart').innerHTML,/iteration F/);
 get('step-seed').value='12345';get('step-seed').events.input();assert.match(get('step-run-config').textContent,/44053/);assert.match(get('step-run-config').textContent,/Inputs changed|Đã đổi/);
 get('step-seed').value='44053';get('step-seed').events.input();let n=0;
 const bad=[{},null,{...valid,seed:1},{...valid,min_pdr:.25},{...valid,steps:[]},{...valid,nodes:[]},{...valid,final_sources:[999]},{...valid,final_connected_coverage:1.1}];
 for(const mutate of [x=>delete x.steps[1].parent_routes,x=>x.steps[1].best_score=NaN,x=>x.steps[1].parent_routes={'1':1},x=>x.steps[0].pheromone_top[0].tau=-1,x=>x.steps[1].iteration_best_score=-999,x=>x.steps[0].ants_examined=5]){const b=clone(valid);mutate(b);bad.push(b);}
 for(const b of bad){data=b;const before=get('step-map').innerHTML;await run();assert.equal(get('step-map').innerHTML,before);assert.match(get('step-status').textContent,/Error:|Lỗi:/);get('step-next').events.click();get('step-prev').events.click();n++;}
 data=valid;await run();for(let i=1;i<=6;i++){get('step-slider').events.input({target:{value:i}});assert.equal(get('step-counter').textContent,`${i} / 6`)}
 console.log(lang, 'actual trace accepted; double-run guard, stale input label, numeric chart axes, all 6 steps, '+n+' malformed traces rejected; valid retry passed');
}})().catch(e=>{console.error(e);process.exit(1)});
