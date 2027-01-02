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

// Exercise the public map with the same seasonal data as the prepared homepage.
{
 const page=fs.readFileSync('index.html','utf8');
 const feed=id=>page.split('id="'+id+'" type="application/json">')[1]?.split('</script>')[0];
 if(feed('routeHeat')){
  const maps=JSON.parse(feed('routeHeat'));
  const js=source('adventures.js');
  const make=new Function('$','TrailMap','ResizeObserver',`
   const icon=()=>'',esc=String,fmt=String,geo={},devicePixelRatio=2;
   ${js.slice(js.indexOf('let heatFeed'),js.indexOf('function showPlace('))}
   return returnMap`);
  for(const place of JSON.parse(feed('albumFeed')).feed.filter(t=>t.summary.section==='place')){
   const outings={'All activities':place.summary.routes};
   for(const p of place.summary.parts)outings[p.sport]=(outings[p.sport]||0)+p.routes;
   assert.deepEqual(Object.fromEntries(Object.entries(maps[place.title]).map(([s,d])=>[s,d.outings])),outings);
   for(const width of [350,850]){
    let dots=0,locationAt;
    const buttons=Object.keys(outings).map(()=>({setAttribute(){}})),tools=[{},{},{}];
    const ctx={scale(){dots=0},beginPath(){},moveTo(){},lineTo(){},stroke(){dots++},arc(x,y,r){assert.ok(Number.isFinite(x+y+r));dots++},fill(){}};
    const canvas={getContext:()=>ctx,setAttribute(){},getBoundingClientRect:()=>({left:11,top:17})};
    const frame={clientWidth:width,clientHeight:340,querySelector:s=>s==='canvas'?canvas:{style:{}},querySelectorAll:()=>tools};
    const label={};
    const host={querySelector:s=>s==='.heatFrame'?frame:label,querySelectorAll:()=>buttons};
    const api={update(){},viewport(w,h,project,inverse){
     locationAt=inverse;
     const [x,y]=project(inverse(30,40));
     assert.ok(Math.abs(x-30)+Math.abs(y-40)<.001)
    }};
    make(id=>id==='routeHeat'?{textContent:feed(id)}:host,api,class{observe(){}})(place);
    assert.match(label.textContent,/^All activities · /);
    const anchor=locationAt(80,120),span=locationAt(180,120)[1]-anchor[1];
    canvas.ondblclick({clientX:91,clientY:137,preventDefault(){}});
    locationAt(80,120).forEach((v,i)=>assert.ok(Math.abs(v-anchor[i])<1e-9));
    assert.ok(Math.abs((locationAt(180,120)[1]-anchor[1])*1.48-span)<1e-9);
    for(const button of buttons){
     button.onclick();assert.ok(dots>0);
     const start=dots;
     const entry=maps[place.title][label.textContent.split(' · ')[0]];
     assert.equal(start,Buffer.from(entry.grid,'base64').length/(entry.lines?10:6));
     if(['Running','Snowshoe'].includes(label.textContent.split(' · ')[0]))assert.ok(entry.lines);
     tools.forEach(b=>b.onclick());
     assert.equal(dots,start)
    }
   }
  }
  console.log('Public heatmap outing totals, sport changes, zoom, and fit passed.');
 }
}
