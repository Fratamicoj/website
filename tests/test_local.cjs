// Optional on-disk integration check for the private development build. No network.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..');
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
const manifest='data/development/library.js';
const hasLibrary=fs.existsSync(path.join(root,manifest));
// A source checkout can precede publication. Exercise the real template
// with an empty feed in that case, leaving the deployed homepage alone.
const html=hasLibrary?read('index.html'):require('node:child_process').execFileSync(
 'python3',['-B','-c',[
  'from strava_sync import feed_html',
  'from processing.destinations import family_page',
  'print(family_page(feed_html([]), "", public=True))'
 ].join('\n')],{cwd:root,encoding:'utf8',maxBuffer:16*1024*1024});
const source=name=>read('src/'+name+'.js');
const code=[source('view').split('function replayProjection')[0],
 'const line=(a,b,f)=>a+(b-a)*f;',source('import').split('async function readTracks')[0],
 source('light').split('function photo(')[0],source('atlas').split('function sample(')[0]].join('\n');
const {fromFeed,groupTrip,hasMapPoint}=new Function(code+'\nreturn {fromFeed,groupTrip,hasMapPoint}')();
const local=html.slice(html.indexOf('async function useLocalAlbums()'),html.indexOf('useLocalAlbums().finally('));
assert.ok(local.includes("location.protocol!=='file:'"));
assert.ok(local.includes("library.expires>Date.now()"));
assert.doesNotMatch(html,/id="filters"|class="(?:tripStamp|cardMap)"|\bactiveFilter\b/);
assert.ok(!local.includes('/* LOCAL_BROWSER */'));
if(!hasLibrary){
 console.log('No local build present. Checked the optional loader only.');
 process.exit(0);
}
function payload(name,key){
 const content=read(name),prefix='document.currentScript.'+key+'=';
 assert.ok(content.startsWith(prefix));
 const raw=JSON.parse(content.slice(prefix.length).trim().slice(0,-1));
 const labels=key==='album'?JSON.stringify({...raw,notes:[],routeNames:[],
    media:raw.media.map(({caption,activityTitle,title,...rest})=>rest)}):content;
 assert.ok(!/strava/i.test(labels),'Check the local '+key+' for provider notices.');
 assert.ok(!/\b(?:mom|dad)\b/i.test(labels), 'Use Susan and John in the local '+key+' labels.');
 return raw;
}
const {feed,albums,expires}=payload(manifest,'library');
if(expires<=Date.now())throw Error('Local build has expired.');
const media=new Set(),covers=new Set(),verified=new Set();
function checkMedia(src){
 assert.match(src,/^data\/development\/media\/[a-f0-9]{64}\.(jpg|webp|png|avif|gif|mp4|mov|webm)$/);
 if(media.has(src))return;
 assert.ok(fs.statSync(path.join(root,src)).size>0);
 media.add(src)
}
let routes=0,photos=0,videos=0,located=0;
for(const entry of feed){
 const card=groupTrip(fromFeed(entry));
 assert.ok(Number.isFinite(card.lat)&&Number.isFinite(card.lon));
 assert.equal(card.cover,entry.cover);
 const s=entry.summary;
 const primary=s.parts.length?s.parts:[entry];
 const all=new Set();
 let n=0,p=0,v=0;
 for(const sub of [...primary,...s.stories,s.ride].filter(x=>x?.id)){
  const f=albums[sub.id];
  assert.match(f,/^data\/development\/albums\/[a-f0-9]{64}\.js$/);
  verified.add(sub.id);
  const raw=payload(f,'album');
  assert.equal(raw.id,entry.id);
  const t=groupTrip(fromFeed(raw));
  assert.equal(raw.tracks.length,t.routes.length);
  assert.equal(raw.media.length,t.media.length);
  if(t.cover)assert.ok(t.media.some(m=>m.src===t.cover&&!m.video));
  for(const m of t.media){
   checkMedia(m.src);
   assert.ok(t.routes[m.routeIndex]);
   if(!m.video)all.add(m.src)
  }
  if(primary.includes(sub)){
   n+=t.routes.length;
   v+=t.media.filter(m=>m.video).length;
   p+=t.media.filter(m=>!m.video).length;
   located+=t.media.filter(hasMapPoint).length
  }
 }
 assert.deepEqual([n,p,v],[s.routes,s.photos,s.videos]);
 routes+=n;photos+=p;videos+=v;
 if(card.cover){
  assert.ok(all.has(card.cover));
  covers.add(card.cover);
 }else assert.equal(p,0);
 if(['Maui','Glens Falls'].includes(entry.title))console.log(entry.title,{routes:n,photos:p,videos:v});
}
assert.equal(verified.size,Object.keys(albums).length);
console.log({adventures:feed.length,distinctCovers:covers.size,verifiedAlbums:verified.size,routes,photos,videos,located,uniqueFiles:media.size});

// Exercise the bundled loader and grid using data-only test doubles.
// No browser, persistent storage, API, or network is used by this test.
async function checkGrid(){
 const noop=()=>{};
 const elements={};
 const make=tag=>({tag,style:{},children:[],classList:{add:noop,remove:noop,toggle:noop},get firstElementChild(){return this.children[0]},value:'',
  append(...items){this.children.push(...items)},before:noop,remove:noop,
  querySelector:()=>({}),replaceChildren(){this.children=[]},setAttribute:noop});
 const $=key=>elements[key]??=make(key);
 let reads=0;
 const document={createElement:make,addEventListener:noop,querySelector:key=>$(key),querySelectorAll:()=>[],head:{append(el){
  if(el.tag!=='script')return;
  reads++;
  if(el.src===manifest)el.library={feed,albums,expires};
  else el.album=payload(el.src,'album');
  el.onload()
 }}};
 const atlas=source('atlas');
 const selectors=atlas.slice(atlas.indexOf('let indexedSource'),atlas.indexOf('function drawDots('));
 const cards=atlas.slice(atlas.indexOf('function cards()'),atlas.indexOf("$('searchNav').onclick"));
 const detail=source('detail');
 const navigate=detail.slice(detail.indexOf('function navigate('),detail.indexOf("window.addEventListener('hashchange'"));
 const functions=[code,source('places'),source('home'),selectors,cards,local,navigate].join('\n');
 const location={protocol:'https:',hash:''};
 const history={replaceState(state,_,hash){this.state=structuredClone(state);location.hash=hash}};
 const viewport={innerWidth:390,innerHeight:844,scrollY:0,
  scrollTo({top}){this.scrollY=top},scrollBy({top}){this.scrollY+=top}};
 const module=new Function('document','$','location','addEventListener','setInterval','window','history',functions+`
  let data=[],searching=false,wide=false,current=0,trip,selected,focusPhoto,filterPhotos;
  const fmtMile=()=>'',displayCover=()=>'',silhouette=()=>'',lead=()=>'',travelStats=()=>'';
  const icon=()=>'',openTrip=t=>{trip=groupTrip(t)},feature=()=>{};
  return {useLocalAlbums,cards,navigate,preview:i=>changeScene(data[i]),search(q){searching=true;$('find').value=q;cards()},
   album:()=>trip,groups:returnGroups,open:i=>{explore(data[i]);location.hash='#'+location.hash;journalReview.navigate()}};
 `)(document,$,location,noop,noop,viewport,history);
 await module.useLocalAlbums();
 assert.equal(reads,0);
 location.protocol='file:';
 await module.useLocalAlbums();
 module.cards();
 const grid=$('cards');
 const visibleCards=()=>grid.children.flatMap(b=>b.className==='yearGroup'?b.children:[b]);
 assert.equal(visibleCards().length,feed.length);
 const years=[...new Set(feed.map(t=>(t.lastDay||t.date||'').slice(0,4)).filter(Boolean))].sort().reverse();
 if(feed.length>8&&years.length>1){
  assert.deepEqual($('years').children.map(b=>b.textContent),years);
  for(const [i,year] of years.entries()){
   assert.equal(grid.children[i].children.length,feed.filter(t=>(t.lastDay||t.date||'').startsWith(year)).length)
  }
 }
 assert.equal(reads,1);
 assert.equal(visibleCards().filter(b=>b.innerHTML.includes('<img ')).length,feed.filter(t=>t.cover).length);
 assert.ok(visibleCards().every(b=>!/(cardMap|tripStamp|<svg)/.test(b.innerHTML)));
 for(const g of module.groups())assert.equal(g.returns.length,feed.filter(t=>t.destination===g.title).length);
 for(const [i,t] of feed.entries()){
  module.preview(i);
  const place=t.summary.section==='place';
  assert.equal($('enterTrip').innerHTML,place?'See adventures':'See adventure');
  $('enterTrip').onclick();
  assert.equal(location.hash,(place?'place/':'album/')+t.id);
  if(t.summary.section==='place'){
   module.open(i);
   assert.ok($('parts').innerHTML.includes('#album/'));
  }else if(['Glens Falls','Maui'].includes(t.title)){
   module.search(t.title.toLowerCase());
   assert.ok($('years').hidden);
   assert.ok(visibleCards().some(b=>b.innerHTML.includes(t.title)));
   module.open(i);
   await new Promise(resolve=>setImmediate(resolve));
   assert.equal(module.album().id,t.id);
   const expected=fromFeed(payload(albums[t.id],'album')).media;
   assert.deepEqual(module.album().media,expected,'Changing the image source must preserve all photo details');
   assert.equal(module.album().routes.length,t.summary.routes)
  }else if(t.title==='Corsica'&&t.date.startsWith('2018')){
   module.search('Corsica');
   const card=visibleCards().find(b=>b.innerHTML.includes('Corsica</h3>')&&b.innerHTML.includes('2018'));
   assert.ok(card);
   let focused;
   card.focus=()=>{focused=card};
   viewport.scrollY=400;
   card.getBoundingClientRect=()=>({top:526-viewport.scrollY});
   card.onclick();
   assert.equal(location.hash,'album/'+t.id);
   location.hash='#'+location.hash;
   module.navigate();
   await new Promise(resolve=>setImmediate(resolve));
   assert.equal(module.album().id,t.id);
   assert.equal($('.crumb').href,'#trips');
   assert.equal(viewport.scrollY,0);
   location.hash=$('.crumb').href;
   history.state=null; // A new link, not a history traversal.
   module.navigate();
   assert.equal(focused,card);
   assert.equal(card.getBoundingClientRect().top,126);
   assert.equal($('find').value,'Corsica');
   console.log('The 2018 Corsica album returned to the selected search result at its original offset.')
  }
 }
 module.search('');
 assert.equal(visibleCards().length,feed.length);
 console.log('One adventure grid, hosted isolation, search, story links, visits, and album selection passed.');
}
checkGrid().catch(e=>{console.error(e.message);process.exitCode=1});
