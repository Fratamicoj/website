// Shared by the file-based website and the loopback reader. The globe starts with small route sketches.
// Replace a sketch with its complete tracks and photo metadata on first visit.
globalThis.journalReview=(()=>{
 const expires=/* DEADLINE */0;
 const check=()=>{if(Date.now()>=expires){if(globalThis.readLocalAlbum)location.reload();else location.replace('about:blank')}};
 check();setInterval(check,15000);addEventListener('pageshow',check);
 document.addEventListener('visibilitychange',check);
 const raw=JSON.parse($('tripFeed').textContent);
 const all=data.map((t,i)=>Object.assign(t,{summary:raw[i].summary}));
 const place=t=>t.summary.section==='place';
 const panel=document.createElement('main');panel.id='chapter';panel.hidden=true;
 $('detail').before(panel);
 const fmt=n=>n.toLocaleString('en-US');
 const stamp=t=>place(t)?adventureYears(t):shortDate(t);
 const storyLabel={mission:'Days walking near the park',bay:'Ride days mentioning the bay loop',hosting:'Days mentioning hosting',patrol:'Ride days mentioning patrol',mitoc:'Ride days mentioning the challenge'};
 const counts=s=>[human(s.days,'day'),s.photos?human(s.photos,'photo'):'',s.videos?human(s.videos,'clip'):''].filter(Boolean).join(' · ');
 const explore=t=>{location.hash=t.returns?visitsHash(t):adventureHash(t.id)};
 function scene(t){
  const s=t.summary;
  const region=[t.region,place(t)&&stamp(t)].filter(Boolean).join(' · ');
  $('coverType').querySelector('.tripPreview').innerHTML=`<span>${esc(region)}<small>${esc(counts(s))}</small></span>`;
  $('enterTrip').innerHTML=icon('map')+(place(t)?'See adventures':'See adventure');
  $('playFeature').textContent=place(t)?'Browse seasons':'Replay';
  $('playFeature').onclick=()=>{location.hash=place(t)?seasonHash(t):'replay/'+albumName(t.id)}
 }
 function targets(s){
  if(!s.targets?.length)return '';
  const max=Math.max(...s.targets.map(row=>row[1]));
  return '<div class="rideGoals"><small>Club targets · 2020</small>'+s.targets.map(([day,km])=>
   `<div><span>${esc(day)}</span><span><i style="width:${100*km/max}%"></i></span><b>${esc(km)} km</b></div>`).join('')+'</div>'
 }
 // Pair seasons by starting year. Keep winter's full label on the page.
 function seasonSpreads(parts){
  const years=new Map();
  for(const p of parts){
   const year=String(p.year).slice(0,4);
   if(!years.has(year))years.set(year,new Map());
   const seasons=years.get(year);
   if(!seasons.has(p.season))seasons.set(p.season,[]);
   seasons.get(p.season).push(p)
  }
  return [...years].sort(([a],[b])=>b.localeCompare(a))
 }
 function seasonColumn(albums){
  const {season,year}=albums[0];
  // Only use a photograph from the album it opens. Other outings get their sport symbol.
  const [lead,...others]=[...albums].sort((a,b)=>Number(!!b.cover)-Number(!!a.cover)||b.photos-a.photos);
  function link(p,feature=false){
   const art=p.cover?`<img loading="lazy" decoding="async" src="${esc(p.cover)}" alt="">`:icon(p.sport);
   return `<a class="${feature?'seasonCover':'seasonEntry'}" href="${adventureHash(p.id)}" data-part="${esc(p.id)}" aria-label="${esc([p.sport,season+' '+year,counts(p)].join(', '))}">
    <span class="seasonArt">${art}</span><span class="seasonText"><strong>${esc(p.sport)}</strong><span>${counts(p)}</span></span>${icon('next')}</a>`
  }
  return `<section class="seasonColumn"><h3><i>${esc(season)}</i> ${esc(year)}</h3>
   <div class="seasonAlbums">${link(lead,true)}${others.length?'<div>'+others.map(p=>link(p)).join('')+'</div>':''}</div></section>`
 }
 let trackShelf=null,returnShelf=null;
 addEventListener('scroll',()=>trackShelf?.(false),{passive:true});
 addEventListener('resize',()=>trackShelf?.(true));
 // Use the destination name in saved links. Local album numbers can change on import.
 function seasonHash(t,year,season,sport){
  const options=new URLSearchParams();
  if(season)options.set('season',season);
  if(sport)options.set('sport',sport);
  return '#seasons/'+albumName(t.id)+(year?'/'+year:'')+(options.toString()?'?'+options:'')
 }
 function seasonBrowser(t,origin){
  const list=$('parts'),rail=$('seasonYears'),parts=t.summary.parts;
  const unique=(rows,key)=>[...new Set(rows.map(p=>p[key]))];
  const seasons=unique(parts,'season');
  let season=seasons.includes(origin?.season)?origin.season:'',sport=origin?.sport||'';
  function filters(id,values,selected,label,choose){
   const node=$(id);
   node.hidden=values.length<2;
   node.innerHTML=['',...values].map(value=>
    `<button type="button" aria-pressed="${value===selected}">${id==='seasonSports'&&value?icon(value):''}${esc(value||label)}</button>`
   ).join('');
   // Keep a restored activity visible on narrow screens without moving the page.
   if(node.scrollWidth>node.clientWidth){
    const active=node.querySelector('[aria-pressed=true]');
    node.scrollLeft=active.offsetLeft+(active.offsetWidth-node.clientWidth)/2
   }
   node.onclick=e=>{
    const button=e.target.closest('button');
    if(!button)return;
    const i=[...node.children].indexOf(button);
    const year=location.hash.match(/^#seasons\/[^/?]+\/(\d{4})(?:\?|$)/)?.[1];
    choose(i?values[i-1]:'');
    draw();
    const mark=[...rail.children].find(a=>a.textContent===year);
    if(mark)mark.visitYear(false);
    else setTimelineHash(seasonHash(t,'',season,sport));
    node.children[i].focus({preventScroll:true})
   }
  }
  function draw(){
   const pool=parts.filter(p=>!season||p.season===season);
   const sports=unique(pool,'sport').sort((a,b)=>a==='Other'?1:b==='Other'?-1:a.localeCompare(b));
   if(!sports.includes(sport)||sports.length===1)sport='';
   filters('seasonNames',seasons,season,'All seasons',value=>season=value);
   filters('seasonSports',sports,sport,'All activities',value=>sport=value);
   const shown=pool.filter(p=>!sport||p.sport===sport);
   const years=seasonSpreads(shown);
   $('seasonCount').textContent=human(shown.length,'adventure');
   list.innerHTML=years.map(([year,groups])=>
    `<div class="seasonPair" data-year="${esc(year)}">${[...groups.values()].map(seasonColumn).join('')}</div>`
   ).join('');
   rail.hidden=years.length<2;
   rail.replaceChildren();
   years.forEach(([year],i)=>{
    const mark=document.createElement('a');
    mark.textContent=year;
    if(!i)mark.setAttribute('aria-current','location');
    linkYear(mark,seasonHash(t,year,season,sport),()=>{
     const pair=list.children[i];
     pair.scrollIntoView({block:'start',behavior:'instant'});
     pair.querySelector('a').focus({preventScroll:true});
     selectYear(mark,false,rail)
    });
    rail.append(mark)
   });
   rail.scrollLeft=rail.scrollTop=0
  }
  draw();
  rail.onpointerdown=dragYears;
  trackShelf=recenter=>{
   if(!rail.hidden)trackYear(rail,list.children,recenter)
  };
  list.onclick=e=>{
   const link=e.target.closest('a[data-part]');
   if(!link||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.defaultPrevented)return;
   const year=link.closest('.seasonPair').dataset.year;
   returnShelf={id:t.id,part:link.dataset.part,year,season,sport,top:link.getBoundingClientRect().top,width:window.innerWidth};
   try{history.replaceState({...history.state,seasonShelf:returnShelf},'',seasonHash(t,year,season,sport))}catch{}
  };
  if(!origin)return false;
  const link=[...list.querySelectorAll('a[data-part]')].find(a=>a.dataset.part===origin.part);
  if(!link){
   const mark=[...rail.children].find(a=>a.textContent===origin.year);
   if(!mark)return false;
   mark.jumpToYear();
   return true
  }
  if(origin.width===window.innerWidth)window.scrollBy({top:link.getBoundingClientRect().top-origin.top,behavior:'instant'});
  else link.scrollIntoView({block:'center',behavior:'instant'});
  link.focus({preventScroll:true});
  trackShelf(true);
  return true
 }

 function showPlace(t,seasons,origin){
  const s=t.summary;
  const stories=s.stories.map((c,i)=>`<article>${c.cover?`<img src="${esc(c.cover)}" alt="">`:''}<div><small>${String(i+1).padStart(2,'0')}</small><h2>${esc(c.title)}</h2><p>${esc(c.body)}</p>${targets(c)}${c.id?`<a href="${adventureHash(c.id)}">${c.days} ${esc((storyLabel[c.key]||'Days').toLowerCase().replace('days',c.days===1?'day':'days'))} →</a>`:''}</div></article>`).join('');
  panel.innerHTML=`<div class="placeHero"><img src="${esc(heroSrc(t))}" alt=""><div><a href="${galleryHash()}">← All adventures</a>
   <small class="recurring">${recurringLabel(t)}</small><h1>${esc(t.title)}</h1>
   <div class="placeRegion">${esc(t.region)} · ${esc(stamp(t))}</div><p>${esc(s.intro)}</p></div></div><section class="chapters">${stories}</section><section class="shelf seasonShelf">
   <div class="seasonTitle"><h2>Through the <i>seasons</i></h2><div id="seasonNames" role="group" aria-label="Season"></div></div>
   <div class="seasonLine"><div id="seasonSports" role="group" aria-label="Activity"></div><span id="seasonCount" role="status"></span></div>
   <div class="archive"><div id="seasonYears" class="yearScale" role="navigation" aria-label="Seasons by starting year" hidden></div><div id="parts"></div></div>
  </section>`;
  if(!seasonBrowser(t,origin)&&seasons)panel.querySelector('.seasonShelf').scrollIntoView({behavior:'instant'})
 }
 let pending,sequence=0;
 async function load(id,replay,n){
  panel.innerHTML='<section class="shelf wait" role="status">Opening the adventure…</section>';
  pending=new AbortController();
  try{
   let item;
   if(globalThis.readLocalAlbum)item=await readLocalAlbum(id,pending.signal);
   else{
    const res=await fetch('album/'+id,{signal:pending.signal,cache:'no-store'});
    if(!res.ok)throw Error();
    item=await res.json()
   }
   if(sequence!==n)return;
   const owner=all.find(t=>t.id===item.id);
   const t=fromFeed(item);
   t.notes=item.notes;
   if(owner.destination==='Corsica'||owner.title==='Corsica'){
    t.backdrop='corsica';t.credit='Coastline © gregoiredavid/france-geojson, Licence Ouverte · Relief by Demis'
   }else if(owner.title==='Mammoth Lakes'&&t.kind==='Downhill'){
    t.backdrop='mammoth';t.credit='Pistes © OpenStreetMap contributors · ODbL 1.0 · Trailcheat'
   }else if(owner.title==='Hiking the Tour du Mont Blanc')t.backdrop='mont-blanc';
   t.region=[owner.region,owner.summary.parts.find(p=>p.id===id)?.season].filter(Boolean).join(' · ');
   t.cover=t.cover||owner.cover;
   const ride=owner.summary.ride;
   panel.hidden=true;
   openTrip(t,'#where_we_went/'+albumName(id));
   const back=document.querySelector('.crumb');
   $('another').hidden=true;
   back.href=place(owner)||ride&&id===ride.id?adventureHash(owner.id):galleryHash();
   if(returnShelf?.part===id){
    const {year,season,sport}=returnShelf;
    back.href=seasonHash(owner,year,season,sport)
   }
   back.textContent='← '+(place(owner)||ride&&id===ride.id?owner.title:'All adventures');
   const collection=collectionFor(owner);
   if(collection?.returns&&id===owner.id&&!fromGallery(owner)){
    back.href=visitsHash(collection);
    back.textContent='← '+collection.title
   }
   $('rideStory')?.remove();
   if(owner.summary.intro&&!place(owner)&&id===owner.id&&!ride){
    const intro=document.createElement('p');intro.id='rideStory';intro.textContent=owner.summary.intro;
    $('detail').querySelector('.tripHero').after(intro)
   }
   if(ride&&id===owner.id){
    const a=document.createElement('a');a.id='rideStory';a.href=adventureHash(ride.id);
    a.textContent='John’s coast-to-coast ride   ·   '+fmt(ride.miles)+' recorded miles across '+ride.days+' days on the bike →';
    $('detail').querySelector('.tripHero').after(a)
   }
   if(mapPath(pageHash()))scrollToRoutes();
   const linked=photoPath(location.hash);
   if(replay)viewer(t,!linked);
   if(linked)openLinkedPhoto(t)
  }catch(e){
   if(n!==sequence)return;
   panel.hidden=false;$('detail').hidden=true;
   panel.innerHTML='<section class="shelf wait">This adventure couldn’t open. Refresh the page and try again. <a href="#adventures">All adventures →</a></section>'
  }
 }
 function navigate(hash=pageHash()){
  ++sequence;pending?.abort();
  trackShelf=null;
  const origin=history.state?.seasonShelf||returnShelf;
  returnShelf=null;
  panel.hidden=true;
  const timeline=hash.match(/^#seasons\/([^/?]+)(?:\/(\d{4}))?(?:\?(.*))?$/);
  const map=mapPath(hash);
  // Public routes can have shorter titles than the same outings on this Mac.
  // Let the map page handle an exact link to one of its published routes.
  const visit=map?.[2]&&publishedMaps?.maps.get(map[1]);
  if(visit&&!visit.placeOnly&&!photoPath(location.hash)&&routeLinks(groupTrip(visit).routes,mapHash(visit)).includes(hash))return false;
  const match=timeline||map||hash.match(/^#(adventure|place|album|replay)\/([a-z0-9_-]+)$/);
  if(!match)return false;
  // Only resolve known album names or exact IDs in this library. A URL
  // must never supply a filename or a new album endpoint.
  const key=map?map[1]:match[2];
  const ids=albumLinks().ids;
  const target=timeline?null:ids.get(key)??ids.get(key.replace(/_biking$/,'_cycling'))??(albumName(key)?key:null);
  const owner=timeline?all.find(t=>place(t)&&[albumName(t.id),encodeURIComponent(t.title),t.id].includes(timeline[1])):
   target&&all.find(t=>t.id===target.split('-')[0]);
  if(!owner)return false;
  const id=timeline?owner.id:target;
  const replay=!timeline&&!map&&match[1]==='replay';
  if(!timeline){
   const canonical=map?'#where_we_went/'+albumName(id)+(map[2]?'/'+map[2]:''):
    replay?'#replay/'+albumName(id):adventureHash(id);
   if(hash!==canonical)replaceHash(canonical)
  }
  if(wide)setWide(false);
  for(const d of $all('dialog[open]'))d.close();
  current=Math.max(0,chapterIndex(owner));
  trip=null;selected=-1;focusPhoto=-1;filterPhotos=false;
  $('goMap').classList.remove('active');$('goTrips').classList.add('active');
  $('landing').hidden=$('detail').hidden=true;panel.hidden=false;
  document.title=owner.title+' · Fratamico Adventures';
  window.scrollTo({top:0,behavior:'instant'});
  if(timeline){
   const params=new URLSearchParams(timeline[3]);
   const sport=params.get('sport')||'';
   const view={year:timeline[2],season:params.get('season')||'',sport:sport==='Biking'?'Cycling':sport};
   replaceHash(seasonHash(owner,view.year,view.season,view.sport));
   const returning=origin?.id===id&&origin.year===view.year&&origin.season===view.season&&origin.sport===view.sport;
   showPlace(owner,true,returning?origin:view)
  }
  else if(place(owner)&&id===owner.id)showPlace(owner,false,origin?.id===id?origin:null);
  else{
   if(origin?.part===id){
    returnShelf=origin;
    try{history.replaceState({...history.state,seasonShelf:origin,adventureGrid:gridOrigin},'',location.hash)}catch{}
   }
   load(id,replay,sequence)
  }
  return true
 }
 return {stamp,counts,scene,explore,navigate}
})();
