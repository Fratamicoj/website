
const geo=/* GEODATA */{};
const human=(n,s,m=s+'s')=>n+' '+(n===1?s:m);
const activityUnit=t=>({Hiking:'hike',Cycling:'ride',Skiing:'run'})[t.kind]||'route';
const mediaCount=t=>human(t.media.length,t.media.some(p=>p.video)?'item':'photo');
const routeCount=t=>human(t.routes.length,activityUnit(t));
const heroSrc=t=>t.cover||(t.placeOnly?placeCover(t):fallbackCover(t));
function groupTrip(t){
 if(t.routes)return t;
 const positions=new Map(t.media.map((m,i)=>[m,i]));
 const parts=[];let last;
 for(let i=0;i<t.points.length;i++){
  const p=t.points[i];if(last!==p[4]||!parts.length){parts.push({start:t.dist[i],points:[]});last=p[4]}
  let segment=parts.at(-1);segment.points.push(p);segment.end=t.dist[i]
 }
 t.routes=parts.map((part,j)=>{
  const {start,end,points}=part;
  const items=t.media.filter(m=>m.routeIndex!=null?m.routeIndex===j:(m.at!=null&&m.at>=start&&(m.at<end||(j===parts.length-1&&m.at<=end))));
  const media=items.map(m=>{m.routeIndex=j;return {...m,albumIndex:positions.get(m),at:m.at==null?null:clamp((m.at-start)/(end-start||1))}});
  const title=t.names?.[j]||(parts.length===1?t.title:(t.kind==='Cycling'?'Ride ':t.kind==='Hiking'?'Hike ':'Run ')+(j+1));
  const r=buildTrip({title,kind:t.routeKinds?.[j]||t.kind,region:t.region,date:t.date,demo:t.demo,cover:media.find(m=>!m.video)?.src||(t.media.some(m=>m.poster)?'':t.cover)},points,media);
  return {...r,start,end,routeIndex:j}
 });
 const middle=t.points[Math.floor(t.points.length/2)];
 t.lat=t.lat??middle[0];t.lon=t.lon??middle[1];
 return t
}
function sample(id,title,region,kind,date,cover,defs,lat,lon){
 let tracks=[],names=[],sources=[],moments=[];
 defs.forEach(([key,name,shots],i)=>{
  let g=geo.allData[key],pts=g?.pts||geo.mt.find(a=>a[0]===key)[1];
  tracks.push(pts);names.push(name);sources.push(g?.src||geo.mtSrc);
  shots.forEach(([src,label,f])=>moments.push({src:src==='film'?(mediaAssets.journal||'journal.mp4'):asset(src),title:label,video:src==='film',routeIndex:i,f}))
 });
 const points=normalize(tracks),d=measure(points).dist;
 let offsets=[0];tracks.forEach(leg=>offsets.push(offsets.at(-1)+leg.length));
 for(const m of moments){let i=m.routeIndex;m.at=line(d[offsets[i]],d[offsets[i+1]-1],m.f)}
 return groupTrip(buildTrip({id,title,region,kind,date,cover:asset(cover),names,sources,demo:true,lat,lon},points,moments))
}
const samples=[
sample('corsica','Corsica','France','Cycling','2025-06-12','t0',[
 ['tour1','Porto-Vecchio to Bastia',[['c0','Morning in Porto-Vecchio',.015],['c1','A stop on the east coast',.53],['c2','The old harbor in Bastia',.99]]],
 ['tour2','Bastia to Ajaccio',[['c3','Into the mountains',.28],['c4','The citadel at Corte',.45],['c5','Coffee in Ajaccio',.98]]],
 ['tour3','Ajaccio to Calvi',[['c6','The red cliffs of Piana',.45],['c7','Looking out over Porto',.52],['c8','The last light in Calvi',.993]]]
],42.15,9.12),
sample('mammoth','Mammoth Mountain','California, USA','Skiing','2025-02-13','t1',[
 ['Upper Road Runner','Upper Road Runner',[['w9','The summit gondola',.14]]],
 ['St. Anton','St. Anton',[['p7','A pocket of powder',.63]]],
 ['Goldhill','Goldhill',[['t1','Through the trees',.4]]],
 ['Lupin','Lupin',[['w10','One more turn',.32],['w11','The ride back up',.95]]]
]),
sample('mont-blanc','Mont Blanc','France, Italy, and Switzerland','Hiking','2024-08-10','t2',[
 ['tmb','Tour du Mont Blanc',[['t2','Above the Chamonix valley',.018],['p1','A pause at the hut',.42],['p2','Sunset on the trail',.91]]]
],45.86,6.9),
sample('fuji','Mount Fuji','Japan','Hiking','2024-07-23','w0',[
 ['fuji','Mount Fuji traverse',[['w0','First light over Fuji',.014],['w1','Across the volcanic slopes',.22],['w2','Through the torii gate',.44]]]
]),
sample('patagonia','Torres del Paine','Patagonia, Chile','Hiking','2024-01-10','w3',[
 ['wpat','The W Trek',[['w5','Beneath the towers',.12],['w3','The Cuernos',.6],['w4','A view of the glacier',.87]]]
]),
sample('milford','Milford Track','South Island, New Zealand','Hiking','2023-11-12','w6',[
 ['nz','Milford Track',[['w8','Above the valley',.45],['w7','The waterfall',.65],['w6','The sound at sunset',.99]]]
]),
sample('dolomites','The Dolomites','Italy','Hiking','2023-09-11','seceda',[
 ['dol','Dolomites high trail',[['p0','A welcome committee',.18],['p1','Strudel for two',.46],['p2','Sunset on the ridge',.89],['film','A day on the trail · Photo film',1]]]
]),
sample('zermatt','Zermatt','Valais, Switzerland','Hiking','2023-01-20','zermatt',[
 ['zer5','Five Lakes Trail',[['p6','The gondola ride',.01],['zermatt','Looking toward the Matterhorn',.32],['p8','Evening in the village',.99]]]
])
];
let data=samples.slice(),current=0,trip=null,selected=-1,worldZoom=1,wx=0,wy=0;
// Authored map pins contain no fabricated routes, recordings, or activity stats.
const placeCards=JSON.parse($('mapFeed')?.textContent||'[]').map(p=>({
 ...p,placeOnly:true,lat:p.pin[0],lon:p.pin[1],date:p.month?p.month+'-01':'',
 lastDay:'',media:[],routes:[],tracksCount:0,kind:'',cover:''
}));
if(placeCards.length)data=[...data,...placeCards].sort((a,b)=>(b.lastDay||b.date).localeCompare(a.lastDay||a.date));
let lastWidth=0;
function sampleList(){return data.filter(t=>t.demo)}

let wide=false, searching=false;
const displayCover=t=>t.demo&&t.id==='corsica'?asset('cover'):heroSrc(t);
const lead=(t)=>`<span class="dash"></span>${[t.region,t.season,shortDate(t)].filter(Boolean).map(esc).join('<i></i>')}`;
const travelStats=t=>[[t.kind,routeCount(t)],['route',fmtMile(t,1)],['photos',mediaCount(t)]].map(([glyph,s])=>`<span class="stat">${icon(glyph)}${s}</span>`).join('');
// Keep the full dated index for links, including every member of a collection.
let indexedSource,chapters,dated,collections,albumNames,publishedMaps;
function tripIndex(){
 if(indexedSource===data)return chapters;
 indexedSource=data;
 albumNames=null;
 const byPlace=new Map();
 collections=new Map();
 chapters=[];
 for(const visit of data){
  if(!visit.seasonal){
   chapters.push(visit);
   if(!visit.destination)continue;
   const key=visit.destination;
   if(!collections.has(key))collections.set(key,{...visit,id:'visits:'+key,title:key,returns:[]});
   const group=collections.get(key);
   group.returns.push(visit);
   if(!group.cover&&visit.cover)group.cover=visit.cover;
   continue
  }
  if(!byPlace.has(visit.title)){
   const chapter={...visit,visits:[]};
   byPlace.set(visit.title,chapter);chapters.push(chapter)
  }
  const chapter=byPlace.get(visit.title);
  chapter.visits.push(visit);
  if(!chapter.cover&&visit.cover)chapter.cover=visit.cover
 }
 for(const [key,group] of collections)if(group.returns.length<2)collections.delete(key);
 dated=chapters;
 chapters=dated.flatMap(t=>{
  const group=collections.get(t.destination);
  if(!group)return [t];
  return group.returns[0]===t?[group]:[]
 });
 return chapters
}
function datedTrips(){tripIndex();return dated}
// Public links describe the album. Only the loader needs the current import's ID.
function albumSlug(text){
 return text.normalize('NFKD').toLowerCase().replace(/\p{M}/gu,'')
  .replace(/[’'ʻ]/g,'').replace(/&/g,' and ').replace(/[^a-z0-9]+/g,'_').replace(/^_|_$/g,'')||'adventure'
}
function albumLinks(){
 const trips=datedTrips();
 if(albumNames)return albumNames;
 const names=new Map(),ids=new Map();
 function add(id,base){
  // Reserve the old c2, c10, ... namespace for existing bookmarks.
  if(/^c\d+$/.test(base))base='album_'+base;
  let name=base,n=2;
  while(ids.has(name))name=base+'_'+n++;
  names.set(id,name);
  ids.set(name,id)
 }
 // Include only as much of the start date as needed to distinguish adventures.
 const counts=new Map();
 const rows=trips.map(t=>{
  const base=albumSlug(t.title),options=[base];
  const date=/^\d{4}(?:-\d{2}){0,2}$/.test(t.date)?t.date.split('-'):[];
  for(const part of date)options.push(options.at(-1)+'_'+part);
  for(const option of options)counts.set(option,(counts.get(option)||0)+1);
  return {t,options}
 });
 for(const {t,options} of rows)add(t.id,options.find(s=>counts.get(s)===1)||options.at(-1));
 for(const t of trips){
  if(!t.summary)continue;
  const parent=names.get(t.id);
  for(const p of t.summary.parts){
   const partName=sport=>parent+'_'+albumSlug([p.season,p.year,sport].join(' '));
   add(p.id,partName(p.sport));
   for(const alias of p.aliases||[]){
    ids.set(alias.id,p.id);
    ids.set(partName(alias.sport),p.id)
   }
  }
  for(const s of t.summary.stories)if(s.id)add(s.id,parent+'_'+albumSlug(s.title));
  if(t.summary.ride)add(t.summary.ride.id,albumSlug(t.summary.ride.title))
 }
 // Each seasonal overview contains several distinct GPS visits. The first
 // visit shares its ID with the overview, so maps need their own lookup.
 const maps=new Map(),mapNames=new Map();
 for(const t of trips){
  for(const visit of t.visits||[t]){
   const base=names.get(t.id)+(t.visits?'_'+albumSlug(visit.date):'');
   let name=base,n=2;
   while(maps.has(name)||t.visits&&ids.has(name))name=base+'_'+n++;
   maps.set(name,visit);
   mapNames.set(visit.id,name)
  }
 }
 return albumNames={names,ids,maps,mapNames,source:data}
}
function albumName(id){return albumLinks().names.get(id)}
function adventureHash(id){return '#adventure/'+albumName(id)}
function mapHash(t){return '#where_we_went/'+(albumLinks().mapNames.get(t.id)||publishedMaps?.mapNames.get(t.id))}
function mapPath(hash){return hash.match(/^#where_we_went\/([a-z0-9_]+)(?:\/([a-z0-9_]+))?$/)}
function photoPath(hash){
 const match=hash.match(/^(#(?:(?:adventure|replay)\/[a-z0-9_]+|where_we_went\/[a-z0-9_]+(?:\/[a-z0-9_]+)?))\/(photo|video)\/([^/]*)$/);
 return match&&{page:match[1],video:match[2]==='video',number:match[3]}
}
function pageHash(){return photoPath(location.hash)?.page||location.hash}
function replaceHash(hash){
 if(location.hash!==hash)try{history.replaceState(history.state,'',hash)}catch{}
}
function namedAlbum(hash){
 const match=hash.match(/^#(?:adventure|album|place)\/([a-z0-9_]+)$/);
 if(!match)return null;
 const id=albumLinks().ids.get(match[1]);
 return id?datedTrips().find(t=>t.id===id):null
}
// These published links used the first recording before the trips had fixed names.
function tripForHash(hash,source=data){
 if(!hash.startsWith('#trip/'))return null;
 const id=hash.slice(6);
 const trip=source.find(t=>encodeURIComponent(t.id)===id);
 if(trip)return trip;
 const alias={
  'family-visit-67a09ae241717a35':'family-visit-75937e21d4277bad', // Cycling Central Europe
  'family-visit-33d4e65efb07ecaa':'family-visit-a41ec84bda24043a', // Bastrop & Austin
  'family-visit-e8cd267688008c12':'family-visit-c9c624686f778c53', // Bogotá
  'family-visit-5f5f1c027baee5d7':'family-visit-c0cff0d76190d82d'  // Paso Robles by Tandem
 }[id];
 return alias?source.find(t=>t.id===alias):null
}
function returnGroups(){tripIndex();return [...collections.values()]}
function collectionFor(t){tripIndex();return collections.get(t.destination)}
const chapterIndex=t=>tripIndex().findIndex(c=>c===t||c.visits?.includes(t)||c.returns?.includes(t));
const visitsHash=t=>'#visits/'+albumSlug(t.title);
const returnInfo=t=>human(t.returns.length,'visit')+' · '+adventureYears(t);
const visitCount=t=>human(t.visits.length,'visit');
const chapterInfo=t=>t.visits?visitCount(t)+' · '+human(t.visits.reduce((n,v)=>n+v.tracksCount,0),'route'):routeCount(t)+' · '+fmtMile(t,1);
function explore(t){
 if(t.returns){location.hash=visitsHash(t);return}
 if(globalThis.journalReview)return journalReview.explore(t);
 if(t.albumPhotos||t.placeOnly||(!t.seasonal&&t.id.startsWith('family-visit-'))){
  location.hash=adventureHash(t.id);return
 }
 if(!t.visits){go(t);return}
 const group='#places/'+encodeURIComponent(t.title);
 if($('destinations'))location.hash=group;else location.href='index.html'+group
}
function changeScene(t){
 $('playFeature').hidden=false;
 const data=tripIndex(),hero=$('still'),recurring=recurringLabel(t);
 const recentPhoto=t.lastDay&&(t.media.find(m=>m.poster)?.poster||[...t.media].reverse().find(m=>!m.video)?.src);
 const picture=recentPhoto||displayCover(t);
 if(hero.src!==picture){
  hero.src=picture;hero.style.objectPosition=t.demo&&t.id==='corsica'?'12% center':'68% center';
  if(!window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches)hero.animate?.([{opacity:.46},{opacity:1}],{duration:420,easing:'ease-out'})
 }
 $('atlas').setAttribute('data-scene',t.demo?t.id:t.lastDay||t.placeOnly?'family':'custom');
 const tier=t.title.length<=8?'':t.title.length<=11?'fitted':t.title.length<=19?'balanced':'extended';
 if(!t.returns&&!t.lastDay&&!t.placeOnly)$('coverType').innerHTML=`<div class="coverDetails ${tier}"><div class="kicker">${lead(t)}</div><h2>${esc(t.title)}</h2><div class="stats">${travelStats(t)}</div></div>`;
 $('enterTrip').onclick=()=>go(t);$('playFeature').onclick=()=>viewer(t,true);
 if(t.returns){
  $('coverType').innerHTML=`<div class="coverDetails ${tier}"><div class="kicker"><span class="dash"></span>${recurring}</div><h2>${esc(t.title)}</h2><div class="tripPreview">${esc(returnInfo(t))}</div></div>`;
  $('enterTrip').innerHTML=icon('map')+'See adventures';
  $('enterTrip').onclick=()=>explore(t);
  $('playFeature').innerHTML='Latest visit '+icon('next');
  $('playFeature').onclick=()=>explore(t.returns[0])
 }else if(t.placeOnly){
  $('coverType').innerHTML='<div class="coverDetails '+tier+'"><div class="kicker"><span class="dash"></span>'+esc(recurring||shortDate(t)||'Places we return to')+'</div><h2>'+esc(t.title)+'</h2><div class="tripPreview">'+esc(t.region)+'</div></div>';
  $('enterTrip').innerHTML=icon('map')+'Explore place';
  $('enterTrip').onclick=()=>explore(t);
  $('playFeature').hidden=true
 }else if(t.lastDay){
  const date=recurring?adventureYears(t):shortDate({...t,date:t.lastDay});
  const preview=recentPhoto?'<img src="'+esc(recentPhoto)+'" alt="">':silhouette(t);
  const kicker=recurring||(current===0?'Most recent':'From the journal')+' <i></i> '+esc(date);
  const label=[t.region,recurring&&date].filter(Boolean).join(' · ')||'Trip journal';
  $('coverType').innerHTML='<div class="coverDetails '+tier+'"><div class="kicker"><span class="dash"></span>'+kicker+'</div><h2>'+esc(t.title)+'</h2><div class="tripPreview">'+preview+'<span>'+esc(chapterInfo(t))+'<small>'+esc(label)+'</small></span></div></div>';
  $('enterTrip').innerHTML=icon('map')+(t.visits?'See adventures':'See adventure');
  $('enterTrip').onclick=()=>explore(t);
  if(t.visits){
   $('playFeature').innerHTML='Latest visit '+icon('next');
   $('playFeature').onclick=()=>go(t.visits[0])
  }else{
   $('playFeature').innerHTML=icon('play')+'Replay trip'
  }
 }
 if(!t.returns&&t.albumPhotos){
  $('enterTrip').innerHTML=icon('photos')+(t.visits?'See adventures':'See adventure');
  $('enterTrip').onclick=()=>explore(t);
  $('playFeature').hidden=false;
  $('playFeature').textContent=t.visits?'View maps':'View map';
  $('playFeature').onclick=()=>openPhotoMap(t)
 }
 if(!t.returns)globalThis.journalReview?.scene(t);
 $('idx').textContent=String(current+1).padStart(2,'0');$('max').textContent=String(data.length).padStart(2,'0');
 $('pace').style.width=100*(current+1)/data.length+'%';
 $('browseTrips').hidden=data.length<2
}
function drawDots(){
 const c=$('world'),a=$('globe'),ratio=Math.min(4,Math.max(2,window.devicePixelRatio||1)*Math.min(worldZoom,2));
 const w=a.clientWidth,h=a.clientHeight;
 if(!w||!h)return;
 c.width=Math.round(w*ratio);c.height=Math.round(h*ratio);
 const ctx=c.getContext('2d');ctx.scale(ratio,ratio);
 let sx=w/geo.N,sy=h/geo.M;
 const step=w<490?2:1;
 const g=ctx.createLinearGradient(0,0,w*.7,h);
 g.addColorStop(0,'#d9d0b7');g.addColorStop(.48,'#f5ebce');g.addColorStop(1,'#97b7ae');ctx.fillStyle=g;
 ctx.beginPath();
 for(let j=0;j<geo.M;j+=step)for(let i of geo.dots[j]){
  if(i%step)continue;
  const x=(i+.5)*sx,y=(j+.5)*sy,r=Math.min(sx,sy)*.348*step;
  ctx.moveTo(x+r,y);ctx.arc(x,y,r,0,Math.PI*2)
 }
 ctx.fill()
}
function dims(){const a=$('globe');return {x:a.offsetLeft,y:a.offsetTop,w:a.clientWidth,h:a.clientHeight,W:$('mapBox').clientWidth,H:$('mapBox').clientHeight}}
function pos(t){let d=dims();return [(t.lon+180)/360*d.w*worldZoom+wx,(84-t.lat)/144*d.h*worldZoom+wy]}
function pick(t){const i=tripIndex().indexOf(t);if(i===current||wide){explore(t);return}feature(i)}
// Keep geographic centers fixed. Resolve overlapping button hit areas by
// distance to the pointer, while keyboard activation uses the focused trip.
function worldPins(){
 const d=dims(),markers=$('markers'),globe=$('globe');
 markers.replaceChildren();$('feature').replaceChildren();
 const data=tripIndex(),chosen=data[current]||data[0],pins=[];
 for(const t of data){
  const [x,y]=pos(t);
  if(x+d.x<0||x+d.x>d.W||y+d.y<0||y+d.y>d.H)continue;
  pins.push({t,x,y})
 }
 globe.style.transform=`translate(${wx}px,${wy}px) scale(${worldZoom})`;
 function target(e,pin){
  if(!e||(e.type==='click'&&e.detail===0)||e.target.closest('.medal,.loc'))return pin;
  const rect=globe.getBoundingClientRect();
  const x=e.clientX-rect.left+wx,y=e.clientY-rect.top+wy;
  const distance=p=>(p.x-x)**2+(p.y-y)**2;
  return pins.reduce((best,p)=>distance(p)<distance(best)?p:best,pin)
 }
 let hovered;
 function highlight(pin){
  if(pin===hovered)return;
  hovered?.button.classList.remove('aimed');
  hovered=pin;
  hovered?.button.classList.add('aimed')
 }
 markers.onpointerleave=()=>highlight(null);
 for(const pin of pins){
  const {t,x,y}=pin,main=t===chosen,p=document.createElement('button');
  pin.button=p;
  // Only the dot size changes in dense areas. Its hit area stays full size.
  const close=pins.some(other=>other!==pin&&Math.hypot(other.x-x,other.y-y)<18);
  p.className='dot'+(main?' hot':'')+(close?' tight':'')+(x+d.x>d.W*.75?' onLeft':'')+(y+d.y<74?' low':'');
  p.style.cssText=`left:${(x-wx)/worldZoom}px;top:${(y-wy)/worldZoom}px;transform:translate(-50%,-50%) scale(${1/worldZoom})`;
  const years=adventureYears(t),where=[t.region,years].filter(Boolean).join(' · ');
  p.setAttribute('aria-label',(main||wide?'Explore ':'Preview ')+t.title+(where?' — '+where:''));
  let mark='';
  if(wide&&pins.length<=16&&d.w>=520&&t.cover&&!close){
   const ox=x+d.x<d.W*.6?40:-40,oy=y+d.y<d.H*.41?46:-46;
   mark=`<span class="stick" style="width:${Math.hypot(ox,oy)}px;transform:rotate(${Math.atan2(oy,ox)}rad)"></span><span class="medal" style="transform:translate(-50%, -50%) translate(${ox}px,${oy}px)"><img alt="" src="${esc(heroSrc(t))}"></span>`
  }
  const photo=t.cover&&!main&&!wide&&!globalThis.journalReview?`<img alt="" src="${esc(heroSrc(t))}">`:'';
  const subtitle=t.region&&years?`<span>${esc(t.region)}</span> · ${esc(years)}`:esc(where);
  p.innerHTML=mark+`<span class="spark"></span><span class="loc">${photo}<span>${esc(t.title)}${where?'<small>'+subtitle+'</small>':''}</span></span>`;
  p.onpointermove=e=>{if(e.pointerType!=='touch')highlight(target(e,pin))};
  p.onclick=e=>pick(target(e,pin).t);
  markers.append(p)
 }
}
function feature(i=0){
 const data=tripIndex();
 current=(i+data.length)%data.length;data.forEach(groupTrip);worldZoom=1;wx=wy=0;
 if(!$('landing').hidden){changeScene(data[current]);drawDots();worldPins()}
}
function setWide(value){
 wide=value;
 $('atlas').classList.toggle('wide',wide);
 $('scaleWorld').hidden=!wide;
 $('fullAtlas').setAttribute('aria-expanded',wide);
 $('fullAtlas').innerHTML=icon(wide?'close':'expand')+(wide?' Close map':' Expand map');
 $('captionBlock').hidden=wide;
 worldZoom=1;wx=wy=0;
 if(!$('landing').hidden){
  if(wide&&dims().w<650)zoomWorld(1.75,...pos(tripIndex()[current]));
  else {drawDots();worldPins()}
 }
}
$('earlier').onclick=()=>feature(current-1);
$('later').onclick=()=>feature(current+1);
$('fullAtlas').onclick=()=>{setWide(!wide);$('atlas').scrollIntoView({block:'start'})};
window.addEventListener('keydown',e=>{
 if($('landing').hidden||trip||document.querySelector('dialog[open]')||['INPUT','SELECT','TEXTAREA'].includes(e.target?.tagName)||window.scrollY>$('atlas').offsetHeight*.6)return;
 if(e.key==='Escape'&&wide)setWide(false);
 if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();feature(current+(e.key==='ArrowLeft'?-1:1))}
});
let finger=null;
$('atlas').addEventListener('touchstart',e=>{
 if(!wide&&!e.target.closest('button')&&e.touches.length===1)finger=[e.touches[0].clientX,e.touches[0].clientY]
},{passive:true});
$('atlas').addEventListener('touchend',e=>{
 if(!finger)return;
 const dx=e.changedTouches[0].clientX-finger[0],dy=e.changedTouches[0].clientY-finger[1];finger=null;
 if(Math.abs(dx)>60&&Math.abs(dx)>Math.abs(dy)*1.8)feature(current+(dx<0?1:-1))
},{passive:true});
function silhouette(t){
 const xy=toXY(t.points),jump=Math.ceil(xy.length/500);
 let path='';
 xy.forEach(([x,y],i)=>{
  const move=i===0||t.points[i-1][4]!==t.points[i][4];
  if(!move&&i%jump!==0&&i<xy.length-1)return;
  path+=(move?'M':'L')+round(x)+' '+round(y)
 });
 return `<svg aria-hidden="true" class="outline" viewBox="0 0 500 310" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="${path}" stroke="#110d0560" stroke-width="19"/><path d="${path}" stroke="currentColor" stroke-width="10"/><circle cx="${xy[0][0]}" cy="${xy[0][1]}" r="15" fill="#ff7c49" stroke="white" stroke-width="6"/></svg>`
}
function cards(){
 const grid=$('cards'),rail=$('years');
 grid.replaceChildren();rail.replaceChildren();
 galleryCards.clear();
 gridOrigin=null;
 $('find').hidden=$('searchbar').hidden=!searching;
 const term=searching?$('find').value.trim().toLowerCase().replace(/^biking$/,'cycling'):'';
 const visible=tripIndex().filter(c=>!term||(c.returns||c.visits||[c]).some(t=>{
  const s=t.summary;
  const nearby={
   'Mammoth Lakes':'Eastern Sierra Mono County Mono Lake Lee Vining Lundy Canyon Lundy Lake Oneida Lake Bishop area Rock Creek Little Lakes Valley June Lake Convict Lake Crowley Lake McGee Creek',
   'San Diego':'Dana Point San Clemente coast North County coast Julian area Mount Laguna Pine Valley Stonewall Peak Aguanga area Palomar Mountain Solana Beach MS Bay to Bay',
   'Orange County Coast':'Newport Beach Irvine Laguna Beach Balboa Island',
   'San Francisco Bay Area':'SFO Stanford Millbrae',
   'Los Angeles':'LAX',
   'Hiking the Southwest':'Kingsland Lake LBJ'
  }[c.title]||'';
  return [t.title,t.destination,t.region,nearby,t.date,t.lastDay,t.kind,...(t.routeKinds||[]),
   ...(s?.kinds||[]),...(s?.stories||[]).map(a=>a.title+' '+a.body),
   ...(s?.parts||[]).map(a=>a.year)].join(' ').toLowerCase().includes(term)
 }));
 // Use the most recent visit for a multi-year album. Leave the globe's
 // sequence alone, and keep undated stories out of the dated groups.
 const years=new Map();
 for(const t of visible){
  const year=(t.lastDay||t.date||'').slice(0,4);
  if(!years.has(year))years.set(year,[]);
  years.get(year).push(t)
 }
 // Include years documented only by a letter, without creating albums.
 if(!term&&typeof editorialData==='function'){
  for(const {year} of editorialData().years||[]){
   if(!years.has(String(year)))years.set(String(year),[])
  }
 }
 const dates=[...years.keys()].filter(Boolean).sort().reverse();
 const timeline=visible.length>8&&dates.length>1&&!term;
 rail.hidden=!timeline;
 grid.classList.toggle('chronology',timeline);
 if(!visible.length)grid.textContent='No matches. Try a place or year.';
 if(!timeline)visible.forEach(t=>addCard(grid,t));
 else{
  for(const year of [...dates,...(years.has('')?['']:[])]){
   const trips=years.get(year),group=document.createElement('div');
   group.className='yearGroup';
   group.setAttribute('role','group');
   group.setAttribute('aria-label',year||'Undated adventures');
   trips.forEach(t=>addCard(group,t,year));
   // The annual letter is editorial context inside the matching gallery year,
   // not a second gallery. Keep the card-only grid intact for its layout rules.
   const review=typeof annualReviewMarkup==='function'?annualReviewMarkup(year,true):'';
   let anchor=group;
   if(review){
    anchor=document.createElement('section');anchor.className='yearSection';
    const copy=document.createElement('div');copy.className='yearReviewWrap';copy.innerHTML=review;
    anchor.append(copy);
    if(trips.length)anchor.append(group)
   }
   grid.append(anchor);
   if(!year)continue;
   const mark=document.createElement('a');
   mark.textContent=year;
   mark.setAttribute('aria-label',year+' · '+(trips.length?human(trips.length,'adventure'):'highlights'));
   linkYear(mark,'#adventures/'+year,()=>{
    $('goMap').classList.remove('active');$('goTrips').classList.add('active');
    const summary=trips.length?null:anchor.querySelector('summary');
    if(summary)summary.parentElement.open=true;
    anchor.scrollIntoView({behavior:'instant',block:'start'});
    (summary||group.firstElementChild).focus({preventScroll:true});
    selectYear(mark)
   });
   rail.append(mark)
  }
  rail.firstElementChild.setAttribute('aria-current','location');
  rail.onpointerdown=dragYears
 }
 grid.setAttribute('data-count',visible.length);
 function addCard(row,t,year){
  groupTrip(t);
  const b=document.createElement('button');b.className='card';
  const stamp=t.returns?adventureYears(t):t.summary?journalReview.stamp(t):t.visits?chapterInfo(t):shortDate(t);
  const record=t.returns?human(t.returns.length,'visit'):t.summary?journalReview.counts(t.summary):t.visits?'Seasons and maps':
    t.placeOnly?'':routeCount(t)+' · '+fmtMile(t,1)+(t.media.length?' · '+mediaCount(t):'');
  if(t.visits)b.classList.add('collectionCard');
  const picture=t.cover?'<img loading="lazy" decoding="async" src="'+esc(t.cover)+'" alt="">':'';
  const recurring=recurringLabel(t),title=`<h3>${esc(t.title)}</h3>`;
  const info=`<span>${esc([t.region,stamp].filter(Boolean).join(' · '))}</span>`;
  const heading=recurring?`<small class="recurring">${recurring}</small>${title}${info}`:info+title;
  b.innerHTML=`<div class="cardImg"><div class="cardArt${picture?'':' withoutPhoto'}">${picture}</div><div class="legend">${heading}${record?'<div class="record">'+esc(record)+'</div>':''}</div></div>`;
  galleryCards.set(t.id,b);
  b.onclick=()=>{
   gridOrigin={id:t.id,hash:year&&!searching?'#adventures/'+year:'#adventures',
    top:b.getBoundingClientRect().top,width:window.innerWidth,
    height:window.innerHeight,search:searching?$('find').value:null};
   // A visitor may have scrolled straight down from the world map.
   rememberGrid(galleryHash());
   explore(t);
   rememberGrid(location.hash)
  };
  row.append(b)
 }
}
// Each history entry owns its position. Never keep a reference to a card
// that a later search, browser Back, or a change of album source can replace.
const galleryCards=new Map();
let gridOrigin=null;
function rememberGrid(hash){
 try{history.replaceState({...history.state,adventureGrid:gridOrigin},'',hash)}
 catch{} // File viewers may restrict history. The in-memory return still works.
}
function fromGallery(t){return gridOrigin?.id===t.id}
function galleryHash(){
 const year=gridOrigin?.hash?.match(/^#(?:adventures|trips)\/(\d{4})$/)?.[1];
 return year?'#adventures/'+year:'#adventures'
}
function restoreGrid(){
 const origin=gridOrigin;
 if(!origin)return false;
 if(origin.search!==(searching?$('find').value:null)){
  searching=origin.search!==null;
  $('find').value=origin.search||'';
  cards()
 }
 const card=galleryCards.get(origin.id);
 if(!card)return false;
 const resized=origin.width!==window.innerWidth||origin.height!==window.innerHeight;
 const margin=window.innerWidth<=800&&!$('years').hidden?72:0;
 const offset=resized?clamp(origin.top,margin,Math.max(margin,window.innerHeight-card.offsetHeight)):origin.top;
 window.scrollBy({top:card.getBoundingClientRect().top-offset,behavior:'instant'});
 card.focus({preventScroll:true});
 gridOrigin=origin;
 rememberGrid(galleryHash());
 if(!$('years').hidden)followYear({type:'resize'});
 return true
}
function setTimelineHash(hash,replace=false){
 if(location.hash===hash)return;
 // Preserve the outer gallery's return card, never a different year's album.
 const state=hash.startsWith('#adventures/')?null:{adventureGrid:gridOrigin};
 try{
  if(replace)history.replaceState(state,'',hash);
  else history.pushState(state,'',hash)
 }catch{location.hash=hash}
}
// Real links support copy, keyboard navigation and opening a year in another tab.
// Jump in place on a normal click so the timeline stays mounted during a drag.
function linkYear(mark,hash,jump){
 mark.href=hash;
 mark.draggable=false;
 mark.jumpToYear=jump;
 mark.visitYear=replace=>{
  setTimelineHash(hash,replace);
  jump()
 };
 mark.onclick=e=>{
  if(e&&(e.button>0||e.ctrlKey||e.metaKey||e.altKey||e.shiftKey))return;
  e?.preventDefault();
  mark.visitYear(false)
 }
}
function showGalleryYear(year){
 if(searching){searching=false;$('find').value='';cards()}
 const mark=Array.from($('years').children).find(a=>a.textContent===year);
 if(!mark)return false;
 mark.jumpToYear();
 return true
}
// Keep touch scrolling native. On a vertical scale a mouse can also scrub
// across years. Capture only after leaving the first mark, preserving clicks.
function dragYears(e){
 const rail=e.currentTarget;
 if(e.pointerType!=='mouse'||e.button!==0||!matchMedia('(min-width:801px)').matches)return;
 const top=rail.getBoundingClientRect().top-rail.scrollTop,step=rail.firstElementChild.offsetHeight;
 let last=e.target,dragged=false;
 rail.onpointermove=move=>{
  if(move.pointerId!==e.pointerId||move.buttons!==1)return;
  const i=clamp(Math.floor((move.clientY-top)/step),0,rail.children.length-1);
  const mark=rail.children[i];
  if(last===mark)return;
  rail.setPointerCapture(e.pointerId);
  last=mark;
  mark.visitYear(dragged);
  dragged=true
 };
 rail.onpointerup=rail.onpointercancel=rail.onlostpointercapture=()=>{rail.onpointermove=null}
}
function selectYear(mark,recenter=false,rail=$('years')){
 const previous=rail.querySelector('[aria-current]');
 if(previous===mark&&!recenter)return;
 previous?.removeAttribute('aria-current');
 mark.setAttribute('aria-current','location');
 // Move only the scale. Scrolling the entire page here would fight the reader.
 rail.scrollTo({
  left:mark.offsetLeft+(mark.offsetWidth-rail.clientWidth)/2,
  top:mark.offsetTop+(mark.offsetHeight-rail.clientHeight)/2,
  behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'
 })
}
function followYear(event){
 const rail=$('years');
 if(rail.hidden||$('landing').hidden)return;
 trackYear(rail,$('cards').children,event.type==='resize')
}
function trackYear(rail,groups,recenter){
 const line=Math.max(100,window.innerHeight*.24);
 let i=rail.children.length-1;
 if(window.scrollY+window.innerHeight<document.documentElement.scrollHeight-2){
  while(i>0&&groups[i].getBoundingClientRect().top>line)i--
 }
 selectYear(rail.children[i],recenter,rail)
}
$('searchNav').onclick=()=>{
 searching=true;cards();location.hash='adventures';
 requestAnimationFrame(()=>{$('trips').scrollIntoView({block:'start'});$('find').focus({preventScroll:true})})
};
$('clearSearch').onclick=()=>{searching=false;$('find').value='';cards()};
$('find').onkeydown=e=>{if(e.key==='Escape')$('clearSearch').click()};
window.addEventListener('scroll',followYear,{passive:true});
window.addEventListener('resize',followYear);


function zoomWorld(s,px,py){
 const {w,h}=dims(),z=clamp(worldZoom*s,1,8);
 wx=clamp(px-(px-wx)*z/worldZoom,w-w*z,0);wy=clamp(py-(py-wy)*z/worldZoom,h-h*z,0);worldZoom=z;
 drawDots();worldPins()
}
function pan(el,allowed,delta){
 let p=null;
 el.addEventListener('pointerdown',e=>{
  if(p||!allowed()||e.target.closest('button,a')||e.button!==0)return;
  p=e
 });
 el.addEventListener('pointermove',e=>{
  if(e.pointerId!==p?.pointerId)return;
  const dx=e.clientX-p.clientX,dy=e.clientY-p.clientY;
  // Keep clicks on the original route or number until a drag actually starts.
  if(!el.hasPointerCapture(e.pointerId)){
   if(Math.hypot(dx,dy)<4)return;
   el.setPointerCapture(e.pointerId)
  }
  p=e;delta(dx,dy)
 });
 const end=e=>{if(e.pointerId===p?.pointerId)p=null};
 el.addEventListener('pointerup',end);
 el.addEventListener('pointercancel',end);
 el.addEventListener('pointerleave',end);
 el.addEventListener('lostpointercapture',e=>{if(e.target===el)end(e)})
}
$('more').onclick=()=>zoomWorld(1.6,...pos(tripIndex()[current]));$('less').onclick=()=>zoomWorld(1/1.6,...pos(tripIndex()[current]));$('reset').onclick=()=>feature(current);
pan($('atlas'),()=>worldZoom>1,(dx,dy)=>{let d=dims();wx=clamp(wx+dx,d.w-d.w*worldZoom,0);wy=clamp(wy+dy,d.h-d.h*worldZoom,0);worldPins()});
function go(t){location.hash=mapHash(t)}

$('find').oninput=cards;
$('menu').onclick=()=>{$('menu').setAttribute('aria-expanded',$('links').classList.toggle('open'))};
$('links').onclick=()=>{$('links').classList.remove('open');$('menu').setAttribute('aria-expanded',false)};
function showAbout(){
 const dialog=$('about'),collage=$('aboutPhotos'),cover=$('aboutPic');
 function showCover(){
  collage.hidden=true;
  cover.src=heroSrc(data[0]);
  cover.hidden=false
 }
 if(aboutSources.length===collage.children.length&&aboutSources.every(Boolean)){
  if(collage.hidden){
   collage.hidden=false;
   cover.hidden=true;
   Array.from(collage.children).forEach((img,i)=>{
    img.onerror=showCover;
    img.src=aboutSources[i]
   })
  }
 }else showCover();
 dialog.showModal();
 dialog.scrollTop=0
}
$('bio').onclick=showAbout;
$('browse').onclick=()=>{$('about').close();location.hash='adventures'};
$all('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
function sampleCredits(){
 if(!sampleList().length)return;
 $('creditBody').innerHTML=`<p>These are example trips. The tracks come from published route files. Images, photo positions, groupings, and trip dates illustrate a family album.</p><p><b>Corsica</b> · Preliminary 2013 Tour de France GPX tracks by Stef@n on Bikemap, collected by Alex Barth. Distances follow the files. Elevation fields were zero, so climbing totals are omitted.</p><ul>${samples[0].sources.map((s,i)=>`<li><a href="${s}" target="_blank" rel="noopener">${esc(samples[0].names[i])}</a></li>`).join('')}</ul><p>Island outline from <a href="https://github.com/gregoiredavid/france-geojson" target="_blank" rel="noopener">France GeoJSON / IGN Admin Express</a> under Licence Ouverte, with <a href="https://commons.wikimedia.org/wiki/File:Corse.jpg" target="_blank" rel="noopener">public domain relief from Demis</a>.</p><p>Mammoth Mountain pistes via Trailcheat and the Tour du Mont Blanc via Hikaya use data © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>, ODbL 1.0. The ski lines show mapped runs.</p><ul>${samples.slice(1).map(t=>`<li><a href="${t.sources[0]}" target="_blank" rel="noopener">${esc(t.title)} · ${t.kind==='Skiing'?'GeoJSON':'GPX'}</a></li>`).join('')}</ul>`;
 if(mediaAssets.c0){
 const btn=document.createElement('button');btn.className='btn primary';btn.textContent='Download Corsica example JSON';btn.onclick=()=>downloadBlob('trips.json',exampleJSON(),'application/json');$('creditBody').append(btn)
 }
 $('credits').showModal()
}
$('sources').onclick=sampleCredits;

