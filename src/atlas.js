
const geo=/* GEODATA */{};
const palette=['#dd4b2e','#146eb0','#7243b8','#097a67','#c6841e','#903456','#383c92'];
const human=(n,s,m=s+'s')=>n+' '+(n===1?s:m);
const activityUnit=t=>({Hiking:'hike',Biking:'ride',Skiing:'run'})[t.kind]||'route';
const mediaCount=t=>human(t.media.length,t.media.some(p=>p.video)?'item':'photo');
const routeCount=t=>human(t.routes.length,activityUnit(t));
const heroSrc=t=>t.cover||fallbackCover(t);
function groupTrip(t){
 if(t.routes)return t;
 const parts=[];let last;
 for(let i=0;i<t.points.length;i++){
  const p=t.points[i];if(last!==p[4]||!parts.length){parts.push({start:t.dist[i],points:[]});last=p[4]}
  let segment=parts.at(-1);segment.points.push(p);segment.end=t.dist[i]
 }
 t.routes=parts.map((part,j)=>{
  const {start,end,points}=part;
  const items=t.media.filter(m=>m.routeIndex!=null?m.routeIndex===j:(m.at!=null&&m.at>=start&&(m.at<end||(j===parts.length-1&&m.at<=end))));
  const media=items.map(m=>{m.routeIndex=j;return {...m,at:m.at==null?null:clamp((m.at-start)/(end-start||1))}});
  const title=t.names?.[j]||(parts.length===1?t.title:(t.kind==='Biking'?'Ride ':t.kind==='Hiking'?'Hike ':'Run ')+(j+1));
  const r=buildTrip({title,kind:t.routeKinds?.[j]||t.kind,region:t.region,date:t.date,demo:t.demo,cover:media.find(m=>!m.video)?.src||t.cover},points,media);
  return {...r,color:palette[j%palette.length],start,end,routeIndex:j}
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
sample('corsica','Corsica','France','Biking','2025-06-12','t0',[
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
let data=samples.slice(),activeFilter='All trips',current=0,trip=null,selected=-1,worldZoom=1,wx=0,wy=0;
let lastWidth=0;
function sampleList(){return data.filter(t=>t.demo)}

let wide=false, searching=false;
const displayCover=t=>t.demo&&t.id==='corsica'?asset('cover'):heroSrc(t);
const lead=(t)=>`<span class="dash"></span>${[t.region,shortDate(t)].filter(Boolean).map(esc).join('<i></i>')}`;
const travelStats=t=>[[t.kind,routeCount(t)],['route',fmtMile(t,1)],['photos',mediaCount(t)]].map(([glyph,s])=>`<span class="stat">${icon(glyph)}${s}</span>`).join('');
// A visit is a detail page. Only recurring destinations combine several
// visits on the globe. Standalone trips with the same name stay independent.
let indexedSource,chapters;
function tripIndex(){
 if(indexedSource===data)return chapters;
 indexedSource=data;
 const byPlace=new Map();
 chapters=[];
 for(const visit of data){
  if(!visit.seasonal){chapters.push(visit);continue}
  if(!byPlace.has(visit.title)){
   const chapter={...visit,visits:[]};
   byPlace.set(visit.title,chapter);chapters.push(chapter)
  }
  const chapter=byPlace.get(visit.title);
  chapter.visits.push(visit);
  if(!chapter.cover&&visit.cover)chapter.cover=visit.cover
 }
 return chapters
}
const chapterIndex=t=>tripIndex().findIndex(c=>c===t||c.visits?.includes(t));
const visitCount=t=>human(t.visits.length,'visit');
const chapterInfo=t=>t.visits?visitCount(t)+' · '+human(t.visits.reduce((n,v)=>n+v.tracksCount,0),'route'):routeCount(t)+' · '+fmtMile(t,1);
function explore(t){
 if(!t.visits){go(t);return}
 const group='#places/'+encodeURIComponent(t.title);
 if($('destinations'))location.hash=group;else location.href='index.html'+group
}
function changeScene(t){
 const data=tripIndex(),hero=$('still');
 const recentPhoto=t.lastDay&&[...t.media].reverse().find(m=>!m.video)?.src;
 const picture=recentPhoto||displayCover(t);
 if(hero.src!==picture){
  hero.src=picture;hero.style.objectPosition=t.demo&&t.id==='corsica'?'12% center':'68% center';
  if(!window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches)hero.animate?.([{opacity:.46},{opacity:1}],{duration:420,easing:'ease-out'})
 }
 $('atlas').setAttribute('data-scene',t.demo?t.id:t.lastDay?'family':'custom');
 const tier=t.title.length<=8?'':t.title.length<=11?'fitted':t.title.length<=19?'balanced':'extended';
 $('coverType').innerHTML=`<div class="coverDetails ${tier}"><div class="kicker">${lead(t)}</div><h2>${esc(t.title)}</h2><div class="stats">${travelStats(t)}</div></div>`;
 $('enterTrip').onclick=()=>go(t);$('playFeature').onclick=()=>viewer(t,true);
 if(t.lastDay){
  const date=shortDate({...t,date:t.lastDay});
  const preview=recentPhoto?'<img src="'+esc(recentPhoto)+'" alt="">':silhouette(t);
  const label=t.visits?'Across the seasons':t.region||'Trip journal';
  $('coverType').innerHTML='<div class="coverDetails '+tier+'"><div class="kicker"><span class="dash"></span>'+(current===0?'Latest trip':'From the journal')+' <i></i> '+esc(date)+'</div><h2>'+esc(t.title)+'</h2><div class="tripPreview">'+preview+'<span>'+esc(chapterInfo(t))+'<small>'+esc(label)+'</small></span></div></div>';
  $('enterTrip').innerHTML=icon('map')+(t.visits?'Explore seasons':'Explore trip');
  $('enterTrip').onclick=()=>explore(t);
  if(t.visits){
   $('playFeature').innerHTML='Latest visit '+icon('next');
   $('playFeature').onclick=()=>go(t.visits[0])
  }else{
   $('playFeature').innerHTML=icon('play')+'Replay trip'
  }
 }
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
function groupList(arr){
 const c=$('locationList');c.replaceChildren();
 for(let item of arr){
  let b=document.createElement('button');b.className='leg';b.innerHTML=`<div><strong>${esc(item.title)}</strong><small>${esc(item.visits?'By season':item.region)} · ${esc(chapterInfo(item))}</small></div><img alt="" src="${esc(heroSrc(item))}">`;
  b.onclick=()=>{$('nearby').close();pick(item)};c.append(b)
 }
 $('nearby').showModal()
}
function worldPins(){
 const d=dims(),mobile=d.w<520;
 $('markers').replaceChildren();$('feature').replaceChildren();
 const data=tripIndex(),chosen=data[current]||data[0];
 const groups=[],ordered=[chosen,...data.filter(t=>t!==chosen)];
 for(let t of ordered){
  const [x,y]=pos(t);if(x+d.x<0||x+d.x>d.W||y+d.y<0||y+d.y>d.H)continue;
  const group=groups.find(g=>!g.main&&Math.hypot(x-g.x,y-g.y)<(mobile?26:29));
  if(group)group.arr.push(t);else groups.push({arr:[t],x,y,main:t===chosen})
 }
 $('globe').style.transform=`translate(${wx}px,${wy}px) scale(${worldZoom})`;
 groups.sort((a,b)=>Number(a.main)-Number(b.main));
 for(let {arr,x,y,main} of groups){
  const t=arr[0],p=document.createElement('button'),[cx,cy]=pos(chosen);
  let overlap=!main&&Math.hypot(cx-x,cy-y)<40;
  let dx=overlap?(x<=cx?-1:1)*(mobile?17:22):0,dy=overlap?(y<=cy?-1:1)*(mobile?16:19):0;
  if(overlap){dx=-(mobile?23:29);dy=dy>0?(mobile?20:25):-(mobile?20:25)}
  if(y+dy<10)dy=Math.abs(dy);
  if(x+dx<10)dx=Math.abs(dx);
  if(x+dx>d.w-8)dx=-Math.abs(dx);
  p.className='dot'+(main?' hot':'')+(arr.length>1?' many':'')+(x>d.w*.75?' onLeft':'')+(y<74?' low':'');
  p.style.cssText=`left:${(x-wx)/worldZoom}px;top:${(y-wy)/worldZoom}px;transform:translate(-50%,-50%) scale(${1/worldZoom}) translate(${dx}px,${dy}px)`;
  const label=arr.map(r=>r.title).join(', ');p.setAttribute('aria-label',(main||wide?'Explore ':'Preview ')+label);
  const bubbleTitle=arr.length>1?human(arr.length,'nearby trip'):t.title;
  const photoSide=y<d.h*.41?1:-1;
  let ox=(x<d.w*.6?1:-1)*(mobile?24:40),oy=photoSide*(mobile?30:46);
  if(overlap){ox=dx*1.45;oy=dy*1.3}
  if(x+ox<35||x+ox>d.w-35)ox=-ox;
  let face=wide&&groups.length<=16&&!mobile&&!!t.cover;
  let mark=face?`<span class="stick" style="width:${Math.hypot(ox,oy)}px;transform:rotate(${Math.atan2(oy,ox)}rad)"></span><span class="medal" style="transform:translate(-50%, -50%) translate(${ox}px,${oy}px)"><img alt="" src="${esc(heroSrc(t))}"></span>`:'';
  let tip=arr.length>1?`<span class="nombre">${arr.length}</span>`:'';
  p.innerHTML=mark+`<span class="spark">${tip}</span>`+`<span class="loc">${!main&&!wide?`<img alt="" src="${esc(heroSrc(t))}">`:''}<span>${esc(bubbleTitle)}</span></span>`;
  p.onclick=()=>arr.length>1?groupList(arr):pick(t);
  $('markers').append(p)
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
 if(trip||document.querySelector('dialog[open]')||['INPUT','SELECT','TEXTAREA'].includes(e.target?.tagName)||window.scrollY>$('atlas').offsetHeight*.6)return;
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
 const data=tripIndex();
 $('filters').innerHTML=['All trips',...activities].map(k=>'<button class="btn" aria-pressed="'+(activeFilter===k)+'">'+(k==='All trips'?'':icon(k))+(k==='All trips'?'All':k)+'</button>').join('');
 $all('#filters button').forEach((b,i)=>b.onclick=()=>{activeFilter=['All trips',...activities][i];cards();$('filters').querySelector('[aria-pressed=true]').focus({preventScroll:true})});
 $('cards').replaceChildren();$('find').hidden=$('searchbar').hidden=!searching;
 let term=searching?$('find').value.trim().toLowerCase():'';
 const visible=data.filter(c=>(c.visits||[c]).some(t=>(activeFilter==='All trips'||t.kind===activeFilter||t.routeKinds?.includes(activeFilter))&&(!term||[t.title,t.kind,t.region,t.date].join(' ').toLowerCase().includes(term))));
 if(!visible.length)$('cards').textContent='No matching trips.';
 visible.forEach(t=>{
  groupTrip(t);
  const b=document.createElement('button');b.className='card';
  b.innerHTML=`<div class="cardImg"><img loading="lazy" src="${esc(heroSrc(t))}" alt=""><div class="tripStamp"><span>${icon(t.kind)}${esc(t.kind)}</span>${silhouette(t)}</div><div class="legend"><span>${esc(shortDate(t))}</span><h3>${esc(t.title)}</h3><div class="record">${routeCount(t)}<i></i>${fmtMile(t,1)}<i></i>${mediaCount(t)}</div></div></div>`;
  if(t.visits){
   b.className+=' collectionCard';
   const badge=b.querySelector('.tripStamp span');
   if(badge){
    badge.innerHTML=icon('map')+'By season';
    b.querySelector('.legend>span').textContent=chapterInfo(t);
    b.querySelector('.record').textContent='Explore seasons and years'
   }
  }
  b.onclick=()=>explore(t);$('cards').append(b);
  if(allowBasemaps&&t.lastDay&&!t.cover){
   const area=b.querySelector('.cardImg');
   if(area){
    const tile=document.createElement('span');tile.className='cardMap';
    area.prepend(tile);
    area.querySelector('.outline')?.remove();
    TrailMap.preview(tile,(t.visits||[t]).flatMap(v=>groupTrip(v).routes.map(r=>r.points)),geo.mt,true)
   }
  }
 });
 $('cards').setAttribute('data-count',visible.length);
 const credit=$('previewCredit');
 credit.innerHTML=allowBasemaps&&visible.some(t=>t.lastDay&&!t.cover)?TrailMap.credits:''
}
$('searchNav').onclick=()=>{
 searching=true;activeFilter='All trips';cards();location.hash='trips';
 requestAnimationFrame(()=>{$('trips').scrollIntoView({block:'start'});$('find').focus({preventScroll:true})})
};
$('clearSearch').onclick=()=>{searching=false;$('find').value='';cards()};
$('find').onkeydown=e=>{if(e.key==='Escape')$('clearSearch').click()};


function zoomWorld(s,px,py){
 const {w,h}=dims(),z=clamp(worldZoom*s,1,8);
 wx=clamp(px-(px-wx)*z/worldZoom,w-w*z,0);wy=clamp(py-(py-wy)*z/worldZoom,h-h*z,0);worldZoom=z;
 drawDots();worldPins()
}
function pan(el,allowed,delta){
 let p=null;
 el.addEventListener('pointerdown',e=>{
  if(!allowed()||e.target.closest('button,a')||e.button!==0)return;
  p=[e.clientX,e.clientY];el.setPointerCapture(e.pointerId)
 });
 el.addEventListener('pointermove',e=>{if(!p)return;delta(e.clientX-p[0],e.clientY-p[1]);p=[e.clientX,e.clientY]});
 el.addEventListener('lostpointercapture',()=>p=null)
}
$('more').onclick=()=>zoomWorld(1.6,...pos(tripIndex()[current]));$('less').onclick=()=>zoomWorld(1/1.6,...pos(tripIndex()[current]));$('reset').onclick=()=>feature(current);
pan($('atlas'),()=>worldZoom>1,(dx,dy)=>{let d=dims();wx=clamp(wx+dx,d.w-d.w*worldZoom,0);wy=clamp(wy+dy,d.h-d.h*worldZoom,0);worldPins()});
function go(t){location.hash='trip/'+encodeURIComponent(t.id)}

$('find').oninput=cards;
$('menu').onclick=()=>{$('menu').setAttribute('aria-expanded',$('links').classList.toggle('open'))};
$('links').onclick=()=>{$('links').classList.remove('open');$('menu').setAttribute('aria-expanded',false)};
$('bio').onclick=()=>{$('aboutPic').src=heroSrc(data[0]);$('about').showModal()};$('browse').onclick=()=>{$('about').close();location.hash='trips'};
$all('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
function credit(){
 let html=`<p>World dots from <a href="https://www.naturalearthdata.com/" target="_blank" rel="noopener">Natural Earth</a> land polygons at 1:50m scale.</p>`;
 if(allowBasemaps)html+='<p>Map data '+TrailMap.credits+'. Ski runs, lifts, and landmarks via <a href="https://github.com/peptoklife/trailcheat/tree/main/ski/mammoth-mountain/data" target="_blank" rel="noopener">Trailcheat</a> from OpenStreetMap, ODbL 1.0.</p>';
 if(sampleList().length){
  html+=`<p>These are example trips. The tracks come from published route files. Images, photo positions, groupings, and trip dates illustrate a family album.</p><p><b>Corsica</b> · Preliminary 2013 Tour de France GPX tracks by Stef@n on Bikemap, collected by Alex Barth. Distances follow the files. Elevation fields were zero, so climbing totals are omitted.</p><ul>${samples[0].sources.map((s,i)=>`<li><a href="${s}" target="_blank" rel="noopener">${esc(samples[0].names[i])}</a></li>`).join('')}</ul><p>Island outline from <a href="https://github.com/gregoiredavid/france-geojson" target="_blank" rel="noopener">France GeoJSON / IGN Admin Express</a> under Licence Ouverte, with <a href="https://commons.wikimedia.org/wiki/File:Corse.jpg" target="_blank" rel="noopener">public domain relief from Demis</a>.</p><p>Mammoth Mountain pistes via Trailcheat and the Tour du Mont Blanc via Hikaya use data © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>, ODbL 1.0. The ski lines show mapped runs.</p><ul>${samples.slice(1).map(t=>`<li><a href="${t.sources[0]}" target="_blank" rel="noopener">${esc(t.title)} · ${t.kind==='Skiing'?'GeoJSON':'GPX'}</a></li>`).join('')}</ul>`
 }
 html+='<p class="note">This journal is for exploring memories. Check current local maps before traveling.</p>';$('creditBody').innerHTML=html;
 if(sampleList().length&&mediaAssets.c0){
 const btn=document.createElement('button');btn.className='btn primary';btn.textContent='Download Corsica example JSON';btn.onclick=()=>downloadBlob('trips.json',exampleJSON(),'application/json');$('creditBody').append(btn)
 }
 $('credits').showModal()
}
$('sources').onclick=$('showCredits').onclick=credit;

