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
const mapNames=new Map([['family-visit-b12','sample_lakes_2025_12_03']]);
new Function('window','document','location','publishedMaps',script.replace('{{destinations}}','"test"'))(window,document,location,{mapNames});
assert.equal(frame.style.display,'none');
const go = (route,source=frame.contentWindow)=>events.message({source,data:{familyRoute:route}});
go('home',{});
go('unrelated');
assert.equal(location.hash,'');
for (const route of ['home','adventures','trip/family-visit-b12','where_we_went/sample_lakes_2025_12_03']){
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

// Exercise the two independent map timelines without loading map tiles.
{
 const heat=source('heatmap.js').replaceAll('{{cell}}','25');
 const html=source('destinations.html');
 assert.doesNotMatch(heat+html+source('adventures.js'),/<select\b/i);
 const nodes={};
 let focused,displayed;
 const get=name=>nodes[name]??={
  children:[],clientWidth:240,offsetWidth:80,offsetLeft:0,
  set innerHTML(value){
   this.markup=value;
   this.children=[...value.matchAll(/<(?:button|a)\b[^>]*>(.*?)<\/(?:button|a)>/g)].map((m,i)=>({
    label:m[1],active:/aria-(?:pressed="true"|current="location")/.test(m[0]),offsetLeft:i*80,offsetWidth:80,
    focus(){focused=this.label}
   }));
  },
  querySelector:get,querySelectorAll(){return this.children}
 };
 const render=new Function('window','parent','document','root','TrailMap','drawHeat',[
   'const h=String, icon=()=>"", qty=(n,s)=>n+" "+s,count=vs=>vs.length;',
   'const visit=v=>"<a>"+v.when+"</a>";',
   heat.slice(heat.indexOf('const bands='),heat.indexOf('function drawHeat(')),
   heat.slice(heat.indexOf('function recurring(')), 'return recurring'
 ].join('\n'))({name:'familyPlaces'},{postMessage:({familyRoute})=>go(familyRoute)},{createElement:()=>get('section')},{appendChild(){}},{controls:''},(_,rows)=>{displayed=rows.map(r=>r.sport)});
 const visit=(season,year,when,...sports)=>({season,year,when,name:'Sample Lakes',heat:sports.map(sport=>({sport,day:when}))});
 render([visit('Winter','2026–27','Nov','Downhill'),visit('Summer','2026','Sep','Cycling','Hike & walk'),
         visit('Winter','2025–26','Dec','Downhill','Snowshoe')]);
 assert.match(get('section').markup,/Recurring adventure/);
 const press=(group,label)=>{
  get(group).children.find(b=>b.label===label).onclick({button:0,preventDefault(){}});
  location.hash='#'+location.hash.replace(/^#/,'');
  assert.equal(focused,label);
  assert.deepEqual(get(group).children.filter(b=>b.active).map(b=>b.label),[label]);
 };
 assert.deepEqual(displayed,['Downhill','Downhill']);
 assert.ok(get('.mapYears').markup.includes('Journal.html#places/Sample%20Lakes?season=Winter&sport=Downhill&year=2025'));
 press('.mapYears','2025–26');
 assert.equal(location.hash,'#places/Sample%20Lakes?season=Winter&sport=Downhill&year=2025');
 assert.deepEqual(get('.visits').children.map(a=>a.label),['Dec']);
 press('.sports','Snowshoe');
 const saved=location.hash;
 assert.equal(saved,'#places/Sample%20Lakes?season=Winter&sport=Snowshoe&year=2025');
 assert.deepEqual(displayed,['Snowshoe']);
 press('.mapSeasons','Summer &amp; fall');
 assert.deepEqual(displayed,['Cycling','Hike & walk']);
 get('section').openPeriod('season=Summer&sport=Biking');
 assert.deepEqual(displayed,['Cycling']);
 press('.sports','Cycling');
 assert.ok(location.hash.includes('sport=Cycling'));
 assert.deepEqual(displayed,['Cycling']);
 assert.deepEqual(get('.mapYears').children.map(b=>b.label),['All years','2026']);
 press('.mapSeasons','Winter');
 assert.deepEqual(displayed,['Downhill','Downhill','Snowshoe']);
 get('.visits').children[0].onfocus();
 assert.deepEqual(displayed,['Downhill']);
 get('.visits').children[0].onblur();
 assert.equal(displayed.length,3);
 get('section').openPeriod(saved.split('?')[1]);
 assert.deepEqual(displayed,['Snowshoe']);
 assert.deepEqual(get('.mapYears').children.filter(b=>b.active).map(b=>b.label),['2025–26']);
 get('section').openPeriod('season=Winter&year=2033');
 assert.deepEqual(displayed,['Downhill','Downhill']);
 console.log('The map timeline updates seasons, years, activities, and visit previews.');
}
