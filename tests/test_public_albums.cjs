// Exercise the actual hosted loader and allow only referenced, checked album JSON into Pages.
const assert=require('node:assert/strict'),fs=require('node:fs'),crypto=require('node:crypto');
const html=fs.readFileSync('index.html','utf8');
const get=(start,end)=>{
 const i=html.indexOf(start),j=html.indexOf(end,i);
 assert.ok(i>=0&&j>i,'Missing '+start);
 return html.slice(i,j)
};
const elements={};
const $=id=>elements[id]??={style:{},before(){}};
for(const id of ['tripFeed','mapFeed','photoFeed','albumFeed']){
 const tag='<script id="'+id+'" type="application/json">';
 $(id).textContent=get(tag,'</script>').slice(tag.length)
}
const index=JSON.parse($('albumFeed').textContent),feed=JSON.parse($('photoFeed').textContent);
assert.equal(index.checksum,feed.checksum);
assert.deepEqual(Object.keys(index).sort(),['albums','checksum','feed']);
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
const files=new Set(Object.values(index.albums).map(h=>'public-albums/'+h+'.json'));
// Pages uses a sparse checkout with the JSON manifest and all album files.
assert.deepEqual(JSON.parse(fs.readFileSync('public-albums/index.json','utf8')),index,'Homepage and album manifest differ');
const unused=fs.readdirSync('public-albums').filter(name=>name.endsWith('.json')&&name!=='index.json'&&!files.has('public-albums/'+name));
if(unused.length)console.warn('Review unreferenced album files before release',unused);
const document={createElement:()=>({}),head:{append(node){assert.ok(!node.src)}}};
const base='https://d1sv1htalr3poi.cloudfront.net/photos/v1/';
const stages=process.argv.includes('--stage'),live=process.argv.includes('--live');
if(stages)fs.mkdirSync('public/public-albums',{recursive:true});
let n=0;
async function fetchAlbum(file){
 assert.ok(files.has(file)&&/^public-albums\/[a-f0-9]{64}\.json$/.test(file));
 assert.ok(!fs.lstatSync(file).isSymbolicLink());
 const bytes=fs.readFileSync(file);
 assert.equal(file,'public-albums/'+sha(bytes)+'.json');
 assert.ok(!/data\/development|file:\/\/|\/Users\/|access_token|secret_access_key/i.test(bytes.toString()));
 const raw=JSON.parse(bytes);
 assert.deepEqual(Object.keys(raw).sort(),['cover','date','id','kind','lastDay','media','routeKinds','routeNames','title','tracks'].filter(k=>k!=='cover'||raw.cover));
 for(const leg of raw.tracks)assert.ok(leg.every(p=>p.length>=2&&p.length<=3&&Number.isFinite(p[0])&&Number.isFinite(p[1])));
 for(const m of raw.media){
  assert.ok(Object.keys(m).every(k=>['src','thumb','video','caption','activityTitle','lat','lon','at','how','routeIndex','poster'].includes(k)));
  if('how' in m)assert.ok(['Multiple passes','Off route','Unpinned'].includes(m.how));
  assert.ok(Number.isInteger(m.routeIndex)&&raw.tracks[m.routeIndex]);
  if('lat' in m||'lon' in m)assert.ok(Number.isFinite(m.lat)&&Number.isFinite(m.lon));
 }
 if(live&&[0,1,Math.floor(files.size/2),files.size-1].includes(n)){
  const res=await fetch('https://fratamicoadventures.com/'+file,{redirect:'error',signal:AbortSignal.timeout(60000)});
  assert.equal(res.status,200);
  assert.equal(sha(Buffer.from(await res.arrayBuffer())),sha(bytes))
 }
 n++;
 if(stages)fs.copyFileSync(file,'public/'+file);
 return {ok:true,json:async()=>raw}
}
const code=[
 'const addEventListener=()=>{};',
 get('const clamp=(x,min=0,max=1)','function replayProjection'), 'const line=(a,b,f)=>a+(b-a)*f;',
 get('const stamp=x=>','async function readTracks'),get('function groupTrip(','function sample('),
 get("let data=JSON.parse($('tripFeed')",'let lastWidth='),get('let indexedSource','function changeScene('),
 get('async function useLocalAlbums()','useLocalAlbums().finally('),
 'let aboutSources=[];return {useLocalAlbums,tripIndex,datedTrips,fromFeed,groupTrip,albumName}'
].join('\n');
const app=new Function('document','$','location','fetch',code)(document,$,{protocol:'https:'},fetchAlbum);
async function test(){
 await app.useLocalAlbums();
 assert.ok(globalThis.journalReview);
 assert.equal(app.datedTrips().length,index.feed.length);
 let routes=0,photos=0,videos=0,pins=0,placements=0;
 for(const entry of app.datedTrips()){
  const s=entry.summary;
  const primary=s.parts.length?s.parts:[entry];
  let r=0,p=0,v=0;
  for(const part of [...primary,...s.stories,s.ride].filter(x=>x?.id)){
   assert.ok(app.albumName(part.id));
   const raw=await globalThis.readLocalAlbum(part.id);
   assert.equal(raw.id,entry.id);
   const t=app.groupTrip(app.fromFeed(raw));
   assert.equal(t.routes.length,raw.tracks.length);
   assert.equal(t.media.length,raw.media.length);
   for(const [i,m] of t.media.entries()){
    // Keep the ordering and route positions computed before the export removed timestamps.
    const original=raw.media[i];
    for(const field of ['src','thumb','at','routeIndex','lat','lon','caption','activityTitle']){
     assert.equal(m[field],original[field],part.id+' media '+i+' changed '+field)
    }
    if(original.how)assert.equal(m.how,original.how);
    assert.equal(m.video,!!original.video);
    assert.ok(m.src.startsWith(base)&&m.src.endsWith(m.video?'.mp4':'.jpg'));
    assert.ok(m.thumb.startsWith(base)&&m.thumb.endsWith('.jpg'));
    assert.ok(t.routes[m.routeIndex]);
    if(primary.includes(part)){
     m.video?v++:p++;
     if(m.lat!=null)pins++;
     placements++;
    }
   }
   if(primary.includes(part))r+=t.routes.length
  }
  assert.deepEqual([r,p,v],[s.routes,s.photos,s.videos]);
  routes+=r;photos+=p;videos+=v
 }
 assert.equal(n,Object.keys(index.albums).length);
 assert.equal(placements,Object.values(feed.cards).reduce((sum,g)=>sum+g.pictures.length,0));
 assert.ok(routes&&photos&&videos);
 console.log('Hosted journal checked',app.tripIndex().length,'cards,',n,'albums,',routes,'routes,',photos,'photos,',videos,'clips,',pins,'recorded locations.')
}
test().catch(error=>{console.error(error.message,error.stack?.split('\n').slice(1,4));process.exitCode=1});
