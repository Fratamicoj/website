// Browser-independent tests of the heatmap aggregation and the family page controls.
const fs = require('node:fs');
const assert = require('node:assert/strict');
const path = require('node:path');
const source = name => fs.readFileSync(path.join(__dirname, '..', 'src', name), 'utf8');
const aggregate = new Function(source('heatmap.js').replaceAll('{{cell}}','25') + '\nreturn coveredDays;')();
const day = '2025-12-31';
const ski = {day, cells:[[0,0],[1,0],[0,0]], uphill:[[0,1]]};
const rows = [ski, ski, {day,cells:[[0,0],[2,0]],uphill:[]}, {...ski,day:'2026-01-01'}];
const flat = aggregate(rows,false);
assert.equal(flat.size,3);
assert.equal(flat.get('0,0').days.size,2);
assert.equal(flat.get('2,0').days.size,1);
assert.equal(aggregate(rows,true).get('0,1').days.size,2);
assert.equal(aggregate([],true).size,0);

const script = source('family.html').split('<script>')[1].split('</script>')[0];
const frame = {contentWindow:{},style:{}}, events = {}, location = {hash:''};
const document = {documentElement:{style:{}},getElementById:()=>frame,querySelectorAll:()=>[]};
const window = {addEventListener:(key,handler)=>{events[key]=handler}};
new Function('window','document','location',script.replace('{{destinations}}','"test"'))(window,document,location);
assert.equal(frame.style.display,'none');
const go = (route,source=frame.contentWindow)=>events.message({source,data:{familyRoute:route}});
go('home',{});
go('unrelated');
assert.equal(location.hash,'');
for (const route of ['home','trip/family-visit-b12']){
 go(route);
 assert.equal(location.hash,route);
 location.hash='#'+route;
 events.hashchange();
 assert.equal(frame.style.display,'none');
 location.hash='#places';
 events.hashchange();
 assert.equal(frame.style.display,'block');
}
console.log('Heatmap day counts, uphill toggle, and journal navigation passed.');
