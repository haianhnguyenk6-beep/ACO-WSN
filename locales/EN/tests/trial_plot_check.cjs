                                                                                      
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assets = path.join(__dirname, '..', 'assets');
const context = vm.createContext({document: {readyState: 'loading', addEventListener() {}}});
context.window = context;
for (const file of ['algorithm_display.js','benchmark_ui.js']) {
  vm.runInContext(fs.readFileSync(path.join(assets,file), 'utf8'),context);
}
const arms = ['v69','v105','v113'];
const trace = Array.from({length:44}, (_,i) => ({delivered: i % 9}));
const runs = Object.fromEntries(arms.map(arm => [arm,{trace,fault_events:[{round:15}]}]));
for (const width of [260,960]) {
  for (const round of [1,15,44]) {
    for (const overlay of [false,true]) {
      const chart = context.renderTrialFigures(runs,'delivered',round,width,overlay);
      const panels = overlay ? 1 : 3;
      assert.equal((chart.match(/<figure\b/g)||[]).length,panels);
      assert.equal((chart.match(/data-tick-round="1"/g)||[]).length,panels);
      assert.equal((chart.match(/data-tick-round="44"/g)||[]).length,panels);
      assert.equal((chart.match(/data-fault-round="15"/g)||[]).length,panels);
      assert.ok(chart.includes('Relay failure at round 15'));
      const values = chart.match(new RegExp('Round '+round+' · <b>'+trace[round-1].delivered+' packets','g'));
      assert.equal(values.length,3);
      const paths = [...chart.matchAll(/<path data-algorithm="([^"]+)" d="([^"]+)"/g)];
      assert.deepEqual(paths.map(m => m[1]),arms);
      assert.equal(new Set(paths.map(m => m[2])).size,1);
      assert.equal((paths[0][2].match(/[ML]/g)||[]).length,round);
    }
  }
}
const single = Object.fromEntries(arms.map(arm => [arm,{trace:[{delivered:0}],fault_events:[]}]));
const one = context.renderTrialFigures(single,'delivered',1,270,true);
assert.equal((one.match(/data-tick-round="1"/g)||[]).length,1);
assert.ok(one.includes('No relay failure scenario'));
assert.doesNotMatch(one,/NaN|Infinity/);
