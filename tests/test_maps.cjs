// Run with node tests/test_maps.cjs. No network connection or family files required.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const read=file=>fs.readFileSync(path.join(__dirname,'..','src',file),'utf8');
const {mt:runs}=JSON.parse(read('routeData.json'));
const maps=read('maps.js').replace('/* MOUNTAIN */{}',read('mammoth.json'));
const [decode,map]=new Function('window',read('vector.js')+maps+'\nreturn [vectorTile,TrailMap]')({});

// A minimal vector tile with a named place at tile coordinate (1, 2).
const message=(tag,bytes)=>[8*tag+2,bytes.length,...bytes];
const string=(tag,text)=>message(tag,Buffer.from(text));
const feature=[...message(2,[0,0]),24,1,...message(4,[9,2,4])];
const layer=[...string(1,'place'),...message(2,feature),...string(3,'name'),...message(4,string(1,'Lake <East>')),120,2];
const bytes=Uint8Array.from(message(3,layer));
const [place]=decode(bytes);
assert.equal(place.props.name,'Lake <East>');
assert.deepEqual(place.lines,[[[1,2]]]);
assert.throws(()=>decode(bytes.slice(0,-1)));

function view(a,b){
 const project=([lat,lon])=>[320+(lon-b)*7400,225+(a-lat)*9400];
 const inverse=(x,y)=>[a+(225-y)/9400,b+(x-320)/7400];
 return map.viewport(640,450,project,inverse,true)
}
assert.deepEqual([...map.credits.matchAll(/href="([^"]+)"/g)].map(m=>m[1]),[
 'https://www.openstreetmap.org/copyright','https://openmaptiles.org/'
]);
assert.equal(map.credits.replace(/<[^>]*>/g,''),'© OpenStreetMap · © OpenMapTiles');
assert.equal(map.controls.split(map.credits).length,2);
assert.deepEqual([...map.controls.matchAll(/<button[^>]*>([^<]+)<\/button>/g)].map(m=>m[1]),['Retry']);
assert.equal(JSON.parse(read('mammoth.json')).license,'https://opendatacommons.org/licenses/odbl/1-0/');
const mountain=view(37.64,-119.02);
const layers={'.geoBase':{},'.geoNames':{},'.mapState':{},'.mapRetry':{}};
map.update({querySelector:selector=>layers[selector]},mountain,runs);
assert.match(layers['.geoNames'].innerHTML,/Main Lodge/);
assert.equal(layers['.mapRetry'].hidden,true);
assert.equal(typeof layers['.mapRetry'].onclick,'function');
const drawing=map.render(mountain,new Map(),runs,1);
assert.match(drawing.labels,/Main Lodge/);
assert.match(drawing.base,/stroke-dasharray/);
assert.equal(map.render(view(32.8,-117.13),new Map(),runs,2).ski,false);
const screen=map.viewport(512,512,([a,b])=>[(b-1)*512,(1-a)*512],(x,y)=>[1-y/512,1+x/512]);
const midpoint=screen.tiles[Math.floor(screen.tiles.length/2)];
assert(midpoint&&screen.tiles.length<=32);
const sample={...place,lines:[[[2048,2048]]]};
const fakeMap=map.render(screen,new Map(screen.tiles.map(t=>[t.key,[sample]])),runs,3);
assert.match(fakeMap.labels,/Lake &#60;East&#62;/);
assert.doesNotMatch(fakeMap.base,/Infinity|NaN/);

// Seasonal destinations collapse across years. Standalone visits do not.
const code=read('atlas.js');
const index=new Function('data',code.slice(code.indexOf('let indexedSource'),code.indexOf('function changeScene'))+';return tripIndex()');
const cards=index([{title:'Mountain',seasonal:true,tracksCount:2},{title:'Island'},
                   {title:'Mountain',seasonal:true,tracksCount:3},{title:'Island'}]);
assert.equal(cards.length,3);
assert.equal(cards[0].visits.length,2);
const trips=[
 {title:'Island',destination:'Shore & Islands',date:'2025-05-01',lat:42,lon:9},
 {title:'Port',date:'2024-04-12',lat:42,lon:9},
 {title:'Island',destination:'Shore & Islands',date:'2022-02-04',lat:40,lon:10},
 {title:'Cliffs',destination:'Coast',date:'2021-01-01',lat:45,lon:9}
];
const linked=index(trips);
assert.equal(linked.length,3);
assert.deepEqual(linked[0].returns,[trips[0],trips[2]]);
assert.deepEqual(linked[0].returns.map(t=>[t.lat,t.lon]),[[42,9],[40,10]]);
assert.deepEqual(linked.slice(1),[trips[1],trips[3]]);
const groups=new Function('data',code.slice(code.indexOf('let indexedSource'),code.indexOf('function changeScene'))+
 ';return [returnGroups(),chapterIndex(data[2]),collectionFor(data[2])]')(trips);
assert.equal(groups[0].length,1);
assert.deepEqual(groups[0][0].returns,[trips[0],trips[2]]);
assert.equal(groups[1],0);
assert.equal(groups[2].title,'Shore & Islands');
console.log('Map decoding, projection, attribution data, ski overlay, and trip grouping passed.');

// These three trip centers are closer than one button width on a phone.
// Switching the highlighted trip must never move a dot or hide a neighbor.
const places=index([
  {title:'Mammoth Lakes',lon:-119,lat:37.6,region:'California',date:'2016-11-22',lastDay:'2026-12-27',summary:{section:'place'}},
  {title:'San Diego',lon:-117,lat:32.7,seasonal:true,date:'2026-12-05',lastDay:'2026-12-05'},
  {title:'Paso Robles',lon:-120.7,lat:35.6,date:'2024-12-31',lastDay:'2025-01-01',destination:'Central Coast'},
  {title:'San Diego',seasonal:true,date:'2025-09-16',lastDay:'2025-09-16'}
]);
const labels=['California · 2016–2026','2025–2026','2025'];
const years=new Function(read('home.js')+'\nreturn adventureYears')();
assert.equal(years({section:'place'}),'');
assert.equal(years({summary:{section:'place'},date:'2026-01-01',lastDay:'2026-12-31'}),'2026');
assert.deepEqual(linked.map(years),['2022–2025','2024','2021']);
const drawPins=new Function('document','$','tripIndex','current','worldZoom','wx','wy','wide','pick','heroSrc',
  read('home.js')+'\n'+
  code.slice(code.indexOf('function dims()'),code.indexOf('function pick('))+
  code.slice(code.indexOf('function worldPins()'),code.indexOf('function feature('))+'worldPins()');
function pinFixture(width,zoom,current,wide){
  const height=width*.42,wx=-width*.16*(zoom-1),wy=-height*.32*(zoom-1);
  const buttons=[],selected=[];
  const globe={style:{},clientWidth:width,clientHeight:height,offsetLeft:0,offsetTop:0,
    getBoundingClientRect:()=>({left:40+wx,top:100+wy})};
  const markers={replaceChildren(){},append(button){buttons.push(button)}};
  const dom={globe,markers,mapBox:globe,feature:{replaceChildren(){}}};
  const document={createElement:()=>({style:{},classList:Object.assign(new Set(),{remove(k){this.delete(k)}}),setAttribute(k,v){this[k]=v}})};
  drawPins(document,k=>dom[k],()=>places,current,zoom,wx,wy,wide,t=>selected.push(t),()=>'');
  assert.equal(buttons.length,places.length);
  for(const [i,t] of places.entries()){
    const b=buttons[i];
    const x=(t.lon+180)/360*width,y=(84-t.lat)/144*height;
    const match=b.style.cssText.match(/^left:([^p]+)px;top:([^p]+)px;transform:translate\(-50%,-50%\) scale\(([^)]+)\)$/);
    assert.ok(match,'Each dot stays centered at its own coordinates.');
    assert.ok(Math.abs(+match[1]-x)<1e-6 && Math.abs(+match[2]-y)<1e-6);
    assert.equal(+match[3],1/zoom);
    assert.equal(b['aria-label'],(i===current||wide?'Explore ':'Preview ')+t.title+' — '+labels[i]);
    assert.equal(b.innerHTML.match(/<small>(.*?)<\/small>/)[1].replace(/<[^>]+>/g,''),labels[i]);
    assert.match(b.innerHTML,/<span class="spark"><\/span>/);
    b.onclick({type:'click',detail:0});
    assert.equal(selected.pop(),t);
    const target={closest:()=>null};
    const at={target,clientX:40+wx+x*zoom,clientY:100+wy+y*zoom};
    // Simulate the higher button intercepting input above another dot.
    const top=buttons[current];
    top.onpointermove({...at,type:'pointermove',pointerType:'mouse'});
    assert.ok(b.classList.has('aimed'));
    top.onclick({...at,type:'click',detail:1});
    assert.equal(selected.pop(),t);
  }
}
for(const [width,zoom,wide] of [[352,1,false],[768,1,false],[800,2,true]]){
  for(let i=0;i<places.length;i++)pinFixture(width,zoom,i,wide);
}
console.log('Separate world pins, fixed positions, pointer selection, and keyboard activation passed.');

// Exercise the route panel's pointer, wheel, and button handlers without fetching tiles.
const detail=read('detail.js');
assert.match(read('atlas.css'),/#geoLayer\s*\{[^}]*touch-action:\s*none/);
const routeControls=new Function('$','requestAnimationFrame','TrailMap',[
  read('home.js'),read('view.js'),read('import.js').split('async function readTracks')[0],
  code.slice(code.indexOf('function pan('),code.indexOf("$('more').onclick")),
  code.split('function sample(')[0],detail.split('function openTrip(')[0],
  `const document={querySelectorAll:()=>[]},icon=()=>'',allowBasemaps=true;
  const trip=groupTrip(fromFeed({title:'Island',kind:'Hiking',
    tracks:[[[42,9],[42.02,9.01]],[[42.02,9.01],[42.04,9.03]]]}));
  let selected=-1;
  return choose;`
].join('\n'));
for(const width of [390,1250]){
  const elements={},frames=[];
  let view;
  const $=id=>elements[id]??={style:{},classList:{toggle(){}},clientWidth:width,clientHeight:500,
    hasPointerCapture(id){return this.captured===id},setPointerCapture(id){this.captured=id},
    setAttribute(k,v){this[k]=v},getBoundingClientRect:()=>({left:10,top:20,width,height:500}),
    addEventListener(name,listener,options){this[name]=listener;if(name==='wheel')assert.equal(options.passive,false)}};
  const choose=routeControls($,fn=>frames.push(fn),{viewport:map.viewport,update:(_,v)=>view=v});
  const flush=()=>frames.splice(0).forEach(fn=>fn());
  const span=()=>view.e-view.west;
  const panel=$('mapPanel');
  function pointer(type,x,y,control=false){
    panel[type]({target:{closest:()=>control},pointerId:1,button:0,
      pointerType:width===390?'touch':'mouse',clientX:x,clientY:y});
    if(type==='pointerup'||type==='pointercancel')delete panel.captured
  }
  function drag(){
    const point=[42.02,9.015],before=view.project(point);
    pointer('pointerdown',100,200);
    pointer('pointermove',125,190);
    pointer('pointermove',150,160);
    assert.equal(panel.captured,1);
    pointer('pointerup',150,160);
    pointer('pointermove',200,220);
    assert.equal(frames.length,1);
    flush();
    assert.deepEqual(view.project(point).map((x,i)=>Math.round(x-before[i])),[50,-40])
  }
  function wheel(deltaY,deltaMode=0){
    let prevented=false;
    $('mapPanel').wheel({deltaY,deltaMode,clientX:10+width*.7,clientY:170,preventDefault(){prevented=true}});
    return prevented
  }
  choose(-1);
  const initial=span();
  const svg=$('geoLayer').innerHTML;
  const lines=[...svg.matchAll(/class="colored" d="([^"]+)" stroke="currentColor"/g)];
  assert.equal(lines.length,2);
  assert.equal(svg.match(/class="tag"[^>]*><rect [^>]*rx=/g).length,2);
  assert.equal(svg.match(/<rect class="tagHit"[^>]*rx=/g).length,2);
  assert.equal($('toggleRoutePhotos').hidden,true);
  assert.equal($('toggleRoutePhotos')['aria-checked'],'false');
  assert.equal(svg.match(/class="routeHit"/g).length,2);
  assert.doesNotMatch(svg,/<use\b/);
  for(const [,d] of lines)assert.ok(svg.includes('d="'+d+'" role="button"'));
  // A tap with slight movement must still reach the route or its number.
  pointer('pointerdown',100,200);
  pointer('pointermove',101,202);
  assert.equal(panel.captured,undefined);
  pointer('pointerup',101,202);
  pointer('pointerdown',100,200,true);
  pointer('pointermove',180,220);
  pointer('pointerup',180,220);
  assert.equal(frames.length,0);
  drag();
  assert.notEqual($('geoLayer').innerHTML,svg);
  $('fit').onclick();
  assert.equal($('geoLayer').innerHTML,svg);
  assert.ok(wheel(60)&&wheel(60));
  assert.equal(frames.length,1);
  flush();
  assert.ok(span()>initial);
  assert.deepEqual(view.project([42.02,9.015]).map(Math.round),[width/2,250]);
  drag();
  $('routeMinus').onclick();flush();
  assert.deepEqual(view.project([42.02,9.015]).map(Math.round),[width/2+34,223]);
  $('fit').onclick();
  assert.equal(span(),initial);
  choose(0);
  const selectedSpan=span();
  drag();
  $('routeMinus').onclick();flush();
  assert.ok(span()>selectedSpan);
  for(let i=0;i<12;i++)wheel(1,2);
  flush();
  assert.ok($('routeMinus').disabled);
  assert.equal(wheel(50),false);
  const widest=span();
  assert.ok(wheel(-3,1));flush();
  assert.ok(span()<widest);
  for(let i=0;i<12;i++)wheel(-200);
  flush();
  assert.ok($('routePlus').disabled);
  assert.equal(wheel(-50),false);
  drag();
  $('fit').onclick();
  assert.equal(span(),initial);
  assert.equal($('geoLayer').innerHTML,svg);
}
console.log('Dragging, wheel zoom, route selection, zoom limits, and fit reset passed at both map widths.');

// Coincident tracks still need distinct, opaque, reachable numbers.
{
 const badge=new Function('byDistance',detail.slice(detail.indexOf('function routeBadge('),detail.indexOf('function makeMap('))+
  'return routeBadge')(()=>[175,195]);
 const placed=[];
 for(let n=0;n<4;n++){
  const [x,y,dx,dy,crowded]=badge({},p=>p,placed,350,390,12);
  assert.ok(!crowded);
  assert.ok(placed.every(([u,v])=>Math.max(Math.abs(u-x-dx),Math.abs(v-y-dy))>=29));
  placed.push([x+dx,y+dy]);
 }
 assert.ok(badge({},p=>p,placed,350,390,12)[4]);
}

// Raising a route moves the existing artwork. Its input targets must stay in place.
{
 const layer={classList:{toggle(_,on){this.dim=on}}};
 const groups=['trace','tag','routeHit','tagHit','leg'].map(kind=>{
  const nodes=[0,1].map(i=>({
   dataset:{leg:String(i)},isConnected:true,
   classList:{hovered:false,add(){this.hovered=true},remove(){this.hovered=false}},
   matches:s=>s===':focus-visible'||s.split(',').includes('.'+kind),
   get nextElementSibling(){return nodes[nodes.indexOf(this)+1]},
   parentNode:{append(node){nodes.splice(nodes.indexOf(node),1);nodes.push(node)}}
  }));
  return nodes
 });
 const [lines,tags,hits,numbers,rows]=groups;
 const all=selector=>groups.flat().filter(el=>selector==='[data-leg].hovered'?el.classList.hovered:
   selector==='[data-leg="'+el.dataset.leg+'"]');
 const bind=new Function('$','$all','selected',detail.slice(detail.indexOf('let pointedRoute='),detail.indexOf('const routePanel='))+
   'return bindRouteHighlight')(()=>layer,all,1);
 [...hits,...numbers,...rows].forEach(bind);
 function check(i){
  assert.ok(layer.classList.dim);
  for(const nodes of groups)assert.deepEqual(nodes.filter(n=>n.classList.hovered).map(n=>+n.dataset.leg),[i]);
  for(const nodes of [lines,tags])assert.equal(+nodes.at(-1).dataset.leg,i);
  for(const nodes of [hits,numbers,rows])assert.deepEqual(nodes.map(n=>+n.dataset.leg),[0,1]);
 }
 for(const target of [rows[0],hits[0],numbers[0]]){
  target.onmouseenter();check(0);
  target.onmouseleave();check(1);
 }
 hits[0].onfocus();check(0);
 rows[1].onmouseenter();check(1);
 rows[1].onmouseleave();check(0);
 hits[0].onblur();check(1);
 console.log('A single foreground route follows pointer, keyboard focus, and selection.');
}
