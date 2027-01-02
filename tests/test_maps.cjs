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
console.log('Map decoding, projection, attribution data, ski overlay, and trip grouping passed.');

// These three trip centers are closer than one button width on a phone.
// Switching the highlighted trip must never move a dot or hide a neighbor.
const places=[
  {title:'Mammoth Lakes',lon:-119,lat:37.6},
  {title:'San Diego',lon:-117,lat:32.7},
  {title:'Paso Robles',lon:-120.7,lat:35.6}
];
const drawPins=new Function('document','$','tripIndex','current','worldZoom','wx','wy','wide','pick','heroSrc','esc',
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
  drawPins(document,k=>dom[k],()=>places,current,zoom,wx,wy,wide,t=>selected.push(t),()=>'',s=>s);
  assert.equal(buttons.length,places.length);
  for(const [i,t] of places.entries()){
    const b=buttons[i];
    const x=(t.lon+180)/360*width,y=(84-t.lat)/144*height;
    const match=b.style.cssText.match(/^left:([^p]+)px;top:([^p]+)px;transform:translate\(-50%,-50%\) scale\(([^)]+)\)$/);
    assert.ok(match,'Each dot stays centered at its own coordinates.');
    assert.ok(Math.abs(+match[1]-x)<1e-6 && Math.abs(+match[2]-y)<1e-6);
    assert.equal(+match[3],1/zoom);
    assert.equal(b['aria-label'],(i===current||wide?'Explore ':'Preview ')+t.title);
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


// Exercise thumbnail visibility, overview numbers, and the gallery shortcut.
const scene=[read('home.js'),read('view.js'),read('import.js').split('async function readTracks')[0],
 read('light.js'),read('atlas.js').split('function sample(')[0],read('detail.js').split('function openTrip(')[0],
 `const icon=()=>'',allowBasemaps=false;
 function pan(){}
 const trip=groupTrip(fromFeed({title:'Trail',kind:'Hiking',
   tracks:[[[42,9],[42.02,9.01]],[[42.02,9.01],[42.04,9.03]]],
   media:[{src:'harbor.jpg',routeIndex:0,at:.2},{src:'unlocated.jpg',routeIndex:1}]}));
 let selected=-1;
 return choose;`].join('\n');
for(const width of [343,805]){
 const elements={};
 const $=id=>elements[id]??={style:{},classList:{toggle(){}},clientWidth:width,clientHeight:370,
   setAttribute(k,v){this[k]=v},addEventListener(){},querySelectorAll(){return []}};
 const choose=new Function('$','document',scene)($,{querySelectorAll:()=>[]});
 const pins=$('routePhotos'),toggle=$('toggleRoutePhotos');
 choose(-1);
 assert.equal(toggle['aria-checked'],'false');
 const drawing=$('geoLayer').innerHTML,album=$('album').innerHTML;
 assert.equal(drawing.match(/<rect [^>]*rx=/g).length,2);
 toggle.onclick();
 assert.equal(pins.hidden,false);
 assert.ok(pins.innerHTML.includes('harbor.jpg'));
 assert.ok(!pins.innerHTML.includes('unlocated.jpg'));
 assert.equal($('geoLayer').innerHTML,drawing);
 assert.equal($('album').innerHTML,album);
 toggle.onclick();
 choose(0);
 assert.equal(pins.hidden,true);
 choose(0,0);
 assert.equal(pins.hidden,false);
 assert.match(pins.innerHTML,/aria-current="true"/);
 choose(1);
 assert.equal(toggle.hidden,true);
}
console.log('Photo switch and matching route markers passed on phone and desktop.');
