// Optional on-disk integration check for the private development build. No network.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const root=path.resolve(__dirname,'..');
const read=p=>fs.readFileSync(path.join(root,p),'utf8');
const html=read('index.html');
const source=name=>read('src/'+name+'.js');
const code=[source('view').split('function replayProjection')[0],
 // Use the family page's sport handling, which keeps Downhill and Cross-country distinct.
 'const line=(a,b,f)=>a+(b-a)*f;',html.slice(html.indexOf('const stamp=x=>'),html.indexOf('async function readTracks')),
 source('light').split('function photo(')[0],source('atlas').split('function sample(')[0]].join('\n');
const {fromFeed,groupTrip,hasMapPoint}=new Function(code+'\nreturn {fromFeed,groupTrip,hasMapPoint}')();
const local=html.slice(html.indexOf('async function useLocalAlbums()'),html.indexOf('useLocalAlbums().finally('));
assert.ok(local.includes("location.protocol!=='file:'"));
assert.ok(local.includes("library.expires>Date.now()"));
assert.doesNotMatch(html,/id="filters"|class="(?:tripStamp|cardMap)"|\bactiveFilter\b/);
assert.ok(!local.includes('/* LOCAL_BROWSER */'));
// The local adventure loader must not append a second, partial photo total.
assert.doesNotMatch(local,/\$\('tripStats'\)\.append| of ['"].*on the map/);
const manifest='data/development/library.js';
if(!fs.existsSync(path.join(root,manifest))){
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
 assert.ok(!s.kinds.includes('Biking'));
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
  if(sub.sport){
   assert.equal(t.kind,sub.sport);
   assert.ok(t.routes.every(route=>route.kind===sub.sport));
  }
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
 if(['Hiking Maui','Glens Falls'].includes(entry.title))console.log(entry.title,{routes:n,photos:p,videos:v});
}
assert.equal(verified.size,Object.keys(albums).length);
console.log({adventures:feed.length,distinctCovers:covers.size,verifiedAlbums:verified.size,routes,photos,videos,located,uniqueFiles:media.size});

// Exercise the bundled loader and grid using data-only test doubles.
// No browser, persistent storage, API, or network is used by this test.
async function checkGrid(){
 const noop=()=>{};
 const elements={};
 const make=tag=>({tag,style:{},children:[],classList:{add:noop,remove:noop,toggle:noop},get firstElementChild(){return this.children[0]},value:'',
  append(...items){this.children.push(...items)},before:noop,remove:noop,addEventListener:noop,
  showModal(){this.open=true},close(){if(this.open){this.open=false;this.onclose?.()}},
  scrollIntoView(){this.scrolled=true},focus(){this.focused=true},
  querySelector:()=>({focus:noop}),replaceChildren(){this.children=[]},setAttribute:noop});
 const $=key=>elements[key]??=make(key);
 $('detail').before=node=>{elements[node.id]=node};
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
 const navigate=detail.slice(detail.indexOf('function routeLinks('),detail.indexOf('function openTrip('))+
  detail.slice(detail.indexOf('function visitDate('),detail.indexOf("window.addEventListener('hashchange'"));
 const viewer=source('light').slice(source('light').indexOf('function photo('));
 const functions=[code,source('cycling'),source('places'),source('home'),selectors,cards,viewer,local,navigate].join('\n');
 const location={protocol:'https:',hash:''};
 const history={replaceState(state,_,hash){this.state=structuredClone(state);location.hash=hash},
  pushState(state,_,hash){this.replaceState(state,_,hash)}};
 const viewport={innerWidth:390,innerHeight:844,scrollY:0,
  scrollTo({top}){this.scrollY=top},scrollBy({top}){this.scrollY+=top}};
 const module=new Function('document','$','location','addEventListener','setInterval','window','history','matchMedia',functions+`
  // The published and local versions may use different names for one outing.
  let data=[fromFeed({id:'family-visit-test',title:'Bastrop & Austin',date:'2026-11-21',
    kind:'Hiking',routeNames:['Hiking · Nov 21'],tracks:[[[42,9],[42.02,9.01]]]})];
  let searching=false,wide=false,current=0,trip,selected,focusPhoto,filterPhotos;
  const fmtMile=()=>'',displayCover=()=>'',silhouette=()=>'',lead=()=>'',travelStats=()=>'';
  const icon=()=>'',openTrip=t=>{trip=groupTrip(t)},feature=()=>{};
  return {useLocalAlbums,cards,navigate,albumLinks,tripIndex,datedTrips,scene:changeScene,preview:i=>changeScene(groupTrip(data[i])),search(q){searching=true;$('find').value=q;cards()},
   album:()=>trip,groups:returnGroups,open:i=>{explore(data[i]);journalReview.navigate()}};
 `)(document,$,location,noop,noop,viewport,history,()=>({matches:false}));
 await module.useLocalAlbums();
 assert.equal(reads,0);
 location.protocol='file:';
 await module.useLocalAlbums();
 module.cards();
 const home=module.tripIndex();
 assert.equal(home.length,new Set(feed.map(t=>t.destination||t.id)).size);
 assert.equal(module.datedTrips().length,feed.length);
 const grid=$('cards');
 const visibleCards=()=>grid.children.flatMap(b=>b.className==='yearGroup'?b.children:[b]);
 assert.equal(visibleCards().length,home.length);
 const years=[...new Set(home.map(t=>(t.lastDay||t.date||'').slice(0,4)).filter(Boolean))].sort().reverse();
 if(home.length>8&&years.length>1){
  assert.deepEqual($('years').children.map(b=>b.textContent),years);
  for(const [i,year] of years.entries()){
   assert.equal(grid.children[i].children.length,home.filter(t=>(t.lastDay||t.date||'').startsWith(year)).length)
  }
 }
 assert.equal(reads,1);
 assert.equal(visibleCards().filter(b=>b.innerHTML.includes('<img ')).length,home.filter(t=>t.cover).length);
 assert.ok(visibleCards().every(b=>!/(cardMap|tripStamp|<svg)/.test(b.innerHTML)));
 const recurring=visibleCards().filter(b=>b.innerHTML.includes('Recurring adventure'));
 assert.deepEqual(recurring.map(b=>b.innerHTML.match(/<h3>(.*?)<\/h3>/)[1]).sort(),
  home.filter(t=>t.returns||t.summary.section==='place').map(t=>t.title.replaceAll('&','&#38;')).sort());
 const {names,ids}=module.albumLinks();
 for(const id of Object.keys(albums)){
  assert.match(names.get(id),/^[a-z0-9]+(?:_[a-z0-9]+)*$/);
  assert.equal(ids.get(names.get(id)),id);
 }
 for(const g of module.groups()){
  assert.equal(g.returns.length,feed.filter(t=>t.destination===g.title).length);
  module.scene(g);
  $('enterTrip').onclick();
  assert.match(location.hash,/^#visits\/[a-z0-9_]+$/);
  module.navigate(false);
  const page=$('returnVisits').innerHTML;
  for(const t of g.returns)assert.ok(page.includes('href="#adventure/'+names.get(t.id)+'"'));
  $('playFeature').onclick();
  assert.equal(location.hash,'#adventure/'+names.get(g.returns[0].id));
 }
 for(const [i,t] of feed.entries()){
  module.preview(i);
  const place=t.summary.section==='place';
  assert.equal($('coverType').innerHTML.includes('Recurring adventure'),place);
  assert.equal($('enterTrip').innerHTML,place?'See adventures':'See adventure');
  $('enterTrip').onclick();
  assert.equal(location.hash,'#adventure/'+names.get(t.id));
  if(['Cycling the California Coast','Cycling the Ohio to Erie Trail'].includes(t.title)){
   const slug=t.title.includes('California')?'cycling_the_california_coast':'cycling_the_ohio_to_erie_trail';
   assert.equal(location.hash,'#adventure/'+slug);
   module.navigate(false);
   await new Promise(resolve=>setImmediate(resolve));
   assert.equal(module.album().title,t.title);
  }
  if(t.title==='Bastrop & Austin'){
   assert.equal(location.hash,'#adventure/bastrop_and_austin');
   for(const hash of ['#album/'+t.id,'#album/bastrop_and_austin','#adventure/bastrop_and_austin']){
    const state=history.state={test:'bookmark'};
    location.hash=hash;
    module.navigate(false);
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(location.hash,'#adventure/bastrop_and_austin');
    assert.equal(module.album().id,t.id);
    assert.deepEqual(history.state,state);
   }
   let onMap=false;
   $('routeHeading').scrollIntoView=()=>{onMap=true};
   location.hash='#where_we_went/bastrop_and_austin';
   module.navigate(false);
   await new Promise(resolve=>setImmediate(resolve));
   assert.ok(onMap);
   assert.equal(module.album().id,t.id);
   location.hash='#where_we_went/bastrop_and_austin/hiking_nov_21';
   module.navigate(false);
   assert.equal(module.album().id,'family-visit-test');
   location.hash='#trip/family-visit-test';
   module.navigate(false);
   await new Promise(resolve=>setImmediate(resolve));
   assert.equal(location.hash,'#where_we_went/bastrop_and_austin');
   assert.equal(module.album().id,t.id);
   history.state=null;
  }
  if(t.summary.section==='place'){
   module.open(i);
   assert.match($('chapter').innerHTML,/<small class="recurring">Recurring adventure<\/small><h1>/);
   if(t.title==='San Diego'){
    assert.match($('chapter').innerHTML,/class="rideChart"/);
    assert.match($('chapter').innerHTML,/John won with a 150-mile ride/);
    assert.doesNotMatch($('chapter').innerHTML,/rideGoals/);
   }
   const markup=$('parts').innerHTML,parts=t.summary.parts;
   const years=[...new Set(parts.map(p=>p.year.slice(0,4)))].sort().reverse();
   assert.deepEqual($('seasonYears').children.map(a=>a.textContent),years);
   const base='#seasons/'+names.get(t.id)+'/';
   location.hash='#place/'+t.id;
   module.navigate(false);
   assert.equal(location.hash,'#adventure/'+names.get(t.id));
   assert.deepEqual($('seasonYears').children.map(a=>a.href),years.map(y=>base+y));
   assert.deepEqual([...markup.matchAll(/data-year="(\d{4})"/g)].map(m=>m[1]),years);
   const links=[...markup.matchAll(/href="#adventure\/([^"]+)"[^>]*>([\s\S]*?)<\/a>/g)];
   assert.deepEqual(links.map(m=>m[1]).sort(),parts.map(p=>names.get(p.id)).sort());
   for(const [,name,card] of links){
    const p=parts.find(a=>a.id===ids.get(name));
    assert.ok(markup.includes('<i>'+p.season+'</i> '+p.year));
    assert.ok(card.includes('<strong>'+p.sport+'</strong>'));
    assert.equal(card.match(/<img [^>]*src="([^"]+)"/)?.[1],p.cover||undefined);
   }
   // Test a copied URL independently of an album's history state and scroll offset.
   const rail=$('seasonYears'),list=$('parts');
   let target;
   Object.assign(rail,{querySelector:()=>null,scrollTo:noop});
   document.documentElement={scrollHeight:20000};
   list.querySelectorAll=()=>[];
   list.children=years.map((_,i)=>({
    getBoundingClientRect:()=>({top:i*1000-viewport.scrollY}),
    scrollIntoView(){target=i},querySelector:()=>({focus:noop})
   }));
   const index=Math.floor(years.length/2);
   rail.children[index].onclick({preventDefault:noop});
   assert.equal(location.hash,base+years[index]);
   assert.equal(target,index);
   for(const width of [390,1250]){
    viewport.innerWidth=width;
    history.state=null;
    target=null;
    module.navigate(false);
    assert.equal(target,index);
    const p=parts.find(row=>row.year.startsWith(years[index]));
    const query=new URLSearchParams({season:p.season,sport:p.sport});
    location.hash='#seasons/'+encodeURIComponent(t.title)+'/'+years[index]+'?'+query;
    module.navigate(false);
    assert.equal(location.hash,base+years[index]+'?'+query);
    assert.equal(rail.children[target].textContent,years[index]);
    const filtered=parts.filter(row=>row.season===p.season&&row.sport===p.sport);
    assert.deepEqual([...list.innerHTML.matchAll(/data-part="([^"]+)"/g)].map(m=>m[1]).sort(),
     filtered.map(row=>row.id).sort());
    let focused=false;
    const link={dataset:{part:p.id},focus(){focused=true},
     getBoundingClientRect:()=>({top:1100-viewport.scrollY}),
     closest:()=>({dataset:{year:years[index]}})};
    viewport.scrollY=900;
    list.onclick({target:{closest:()=>link}});
    const shelf={hash:location.hash,state:history.state};
    const visit=async(hash,state)=>{
     location.hash=hash;history.state=state;module.navigate();
     await new Promise(resolve=>setImmediate(resolve))
    };
    await visit('#album/'+p.id,null);
    assert.equal(location.hash,'#adventure/'+names.get(p.id));
    const albumState=history.state;
    assert.equal($('.crumb').href,shelf.hash);
    list.querySelectorAll=()=>[link];
    await visit(shelf.hash,shelf.state);
    assert.equal(focused,true);
    assert.equal(viewport.scrollY,900);
    await visit('#adventure/'+names.get(p.id),albumState);
    assert.equal($('.crumb').href,shelf.hash);
    await visit($('.crumb').href,null);
    assert.equal(viewport.scrollY,900);
    list.querySelectorAll=()=>[];
    location.hash=base+years[index]
   }
   viewport.innerWidth=390;
   console.log(t.title+' · '+parts.length+' seasonal albums across '+years.length+' years, with direct and filtered year links.');
  }else if(t.title==='East Africa'){
   const page='#adventure/east_africa';
   history.state=null;
   location.hash=page+'/photo/12';
   module.navigate(false);
   await new Promise(resolve=>setImmediate(resolve));
   const list=module.album().media;
   assert.equal($('light').open,true);
   const target=list.filter(m=>!m.video)[11];
   assert.ok($('big').innerHTML.includes(target.src));
   const tile=$('#album [data-index="'+list.indexOf(target)+'"]');
   assert.ok(tile.focused&&tile.scrolled);
   let photos=0,videos=0;
   for(const m of list){
    const hash=page+(m.video?'/video/'+(++videos):'/photo/'+(++photos));
    location.hash=hash;
    module.navigate(false);
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(location.hash,hash);
    assert.ok($('big').innerHTML.includes(m.src));
    $('light').close();
    assert.equal(location.hash,page);
   }
   console.log('East Africa · '+photos+' photos and '+videos+' videos opened by link and closed to the adventure.');
  }else if(['Glens Falls','Hiking Maui'].includes(t.title)){
   module.search(t.title.toLowerCase());
   assert.ok($('years').hidden);
   assert.ok(visibleCards().some(b=>b.innerHTML.includes(t.title)));
   module.open(i);
   await new Promise(resolve=>setImmediate(resolve));
   assert.equal(module.album().id,t.id);
   const expected=fromFeed(payload(albums[t.id],'album')).media;
   assert.deepEqual(module.album().media,expected,'Changing the image source must preserve all photo details');
   assert.equal(module.album().routes.length,t.summary.routes)
  }else if(t.destination==='Corsica'&&t.date.startsWith('2018')){
   module.search('Corsica');
   const card=visibleCards().find(b=>b.innerHTML.includes('Corsica</h3>')&&b.innerHTML.includes('2018'));
   assert.ok(card);
   let focused;
   card.focus=()=>{focused=card};
   viewport.scrollY=400;
   card.getBoundingClientRect=()=>({top:526-viewport.scrollY});
   card.onclick();
   assert.equal(location.hash,'#visits/corsica');
   module.navigate();
   assert.match($('returnVisits').innerHTML,/href="#adventure\/cycling_corsica_2018"/);
   location.hash='#adventure/cycling_corsica_2018';
   module.navigate();
   await new Promise(resolve=>setImmediate(resolve));
   assert.equal(module.album().id,t.id);
   assert.equal($('.crumb').href,'#visits/corsica');
   assert.equal(viewport.scrollY,0);
   location.hash=$('.crumb').href;
   module.navigate();
   assert.match($('returnVisits').innerHTML,/href="#adventures"/);
   location.hash='#adventures';
   history.state=null; // A new link, not a history traversal.
   module.navigate();
   assert.equal(focused,card);
   assert.equal(card.getBoundingClientRect().top,126);
   assert.equal($('find').value,'Corsica');
   console.log('The 2018 Corsica album returned to the selected search result at its original offset.')
  }
 }
 if(feed.some(t=>t.title==='Mammoth Lakes')){
  for(const area of ['Mono County','Mono Lake','Eastern Sierra','Bishop area','Lundy Canyon','Rock Creek']){
   module.search(area);
   assert.ok(visibleCards().some(b=>b.innerHTML.includes('Mammoth Lakes</h3>')),area);
  }
 }
 for(const [term,title] of [['Dana Point','San Diego'],['Millbrae','San Francisco Bay Area'],
                           ['Kingsland','Hiking the Southwest'],['Sonoma','Napa & Sonoma']]){
  if(!home.some(t=>t.title===title))continue;
  module.search(term);
  assert.ok(visibleCards().some(b=>b.innerHTML.includes('<h3>'+title.replaceAll('&','&#38;')+'</h3>')),term);
 }
 module.search('');
 assert.equal(visibleCards().length,home.length);
 for(const t of feed)for(const p of t.summary.parts){
  const name=names.get(p.id);
  if(p.sport==='Cycling')assert.match(name,/_cycling$/);
  for(const alias of p.aliases||[]){
   assert.ok(!albums[alias.id]);
   const suffix=p.sport.toLowerCase().replace(/-/g,'_');
   assert.ok(name.endsWith('_'+suffix));
   const oldName=name.slice(0,-suffix.length)+alias.sport.toLowerCase().replace(/-/g,'_');
   for(const key of [alias.id,oldName.replace(/_cycling$/,'_biking')]){
    history.state=null;
    location.hash='#album/'+key;
    module.navigate(false);
    await new Promise(resolve=>setImmediate(resolve));
    assert.equal(location.hash,'#adventure/'+name);
    assert.equal(module.album().kind,p.sport);
    assert.equal(module.album().routes.length,p.routes);
    if(t.title==='Mammoth Lakes'&&p.sport==='Downhill')assert.equal(module.album().backdrop,'mammoth');
   }
  }
 }
 console.log('One adventure grid, hosted isolation, search, story links, visits, and album selection passed.');
}
checkGrid().catch(e=>{console.error(e.stack);process.exitCode=1});
