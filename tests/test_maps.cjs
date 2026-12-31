// Run with node tests/test_maps.cjs. No network connection or family files required.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const read=file=>fs.readFileSync(path.join(__dirname,'..','src',file),'utf8');
const {mt:runs}=JSON.parse(read('routeData.json'));
const maps=read('maps.js').replace('/* MOUNTAIN */{}',read('mammoth.json'));
const [decode,map]=new Function(read('vector.js')+maps+'\nreturn [vectorTile,TrailMap]')();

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
assert.equal(JSON.parse(read('mammoth.json')).license,'https://opendatacommons.org/licenses/odbl/1-0/');
const mountain=view(37.64,-119.02);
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
