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
 const stamp=t=>place(t)?[...new Set([t.date.slice(0,4),t.lastDay.slice(0,4)])].join(' – '):shortDate(t);
 const storyLabel={mission:'Days walking near the park',bay:'Ride days mentioning the bay loop',hosting:'Days mentioning hosting',patrol:'Ride days mentioning patrol',mitoc:'Ride days mentioning the challenge'};
 const counts=s=>[human(s.days,'day'),s.photos?human(s.photos,'photo'):'',s.videos?human(s.videos,'clip'):''].filter(Boolean).join(' · ');
 const explore=t=>{location.hash=t.returns?visitsHash(t):(place(t)?'place/':'album/')+t.id};
 function scene(t){
  const s=t.summary;
  $('coverType').querySelector('.tripPreview').innerHTML=`<span>${esc(t.region)}<small>${esc(counts(s))}</small></span>`;
  $('enterTrip').innerHTML=icon('map')+(place(t)?'See adventures':'See adventure');
  $('playFeature').textContent=place(t)?'Browse seasons':'Replay';
  $('playFeature').onclick=()=>{location.hash=(place(t)?'seasons/':'replay/')+t.id}
 }
 function targets(s){
  if(!s.targets?.length)return '';
  const max=Math.max(...s.targets.map(row=>row[1]));
  return '<div class="rideGoals"><small>Club targets · 2020</small>'+s.targets.map(([day,km])=>
   `<div><span>${esc(day)}</span><span><i style="width:${100*km/max}%"></i></span><b>${esc(km)} km</b></div>`).join('')+'</div>'
 }
 function showPlace(t,seasons){
  const s=t.summary;
  const stories=s.stories.map((c,i)=>`<article>${c.cover?`<img src="${esc(c.cover)}" alt="">`:''}<div><small>${String(i+1).padStart(2,'0')}</small><h2>${esc(c.title)}</h2><p>${esc(c.body)}</p>${targets(c)}${c.id?`<a href="#album/${c.id}">${c.days} ${esc((storyLabel[c.key]||'Days').toLowerCase().replace('days',c.days===1?'day':'days'))} →</a>`:''}</div></article>`).join('');
  const choices=(key,word)=>`<select id="choose-${key}" aria-label="${word}"><option value="">${word}</option>${[...new Set(s.parts.map(p=>p[key]))].map(value=>`<option>${esc(value)}</option>`).join('')}</select>`;
  panel.innerHTML=`<div class="placeHero"><img src="${esc(heroSrc(t))}" alt=""><div><a href="#trips">← All adventures</a><small>${esc(t.region)} · ${esc(stamp(t))}</small><h1>${esc(t.title)}</h1><p>${esc(s.intro)}</p></div></div><section class="chapters">${stories}</section><section class="shelf"><h2>Through the <i>seasons</i></h2><div class="choices">${choices('year','All years')}${choices('season','All seasons')}${choices('sport','All activities')}</div><div id="parts"></div></section>`;
  function draw(){
   const parts=s.parts.filter(p=>['year','season','sport'].every(k=>!$('choose-'+k).value||$('choose-'+k).value===p[k]));
   $('parts').innerHTML=parts.map(p=>`<a href="#album/${p.id}"><img loading="lazy" src="${esc(p.cover||heroSrc(t))}" alt=""><span>${esc(p.year)} · ${esc(p.season)}<strong>${esc(p.sport)}</strong>${counts(p)}</span>${icon('next')}</a>`).join('')||'No recorded outings for this combination.'
  }
  $all('.choices select').forEach(v=>v.onchange=draw);draw();
  if(seasons)panel.querySelector('.shelf').scrollIntoView({behavior:'instant'})
 }
 let pending,sequence=0;
 async function load(id,replay,n){
  panel.innerHTML='<section class="shelf wait" role="status">Opening the album…</section>';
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
   if(owner.title==='Corsica'){
    t.backdrop='corsica';t.credit='Coastline © gregoiredavid/france-geojson, Licence Ouverte · Relief by Demis'
   }else if(owner.title==='Mammoth Lakes'&&t.kind==='Downhill'){
    t.backdrop='mammoth';t.credit='Pistes © OpenStreetMap contributors · ODbL 1.0 · Trailcheat'
   }else if(owner.title==='Tour du Mont Blanc')t.backdrop='mont-blanc';
   t.region=[owner.region,owner.summary.parts.find(p=>p.id===id)?.season].filter(Boolean).join(' · ');
   t.cover=t.cover||owner.cover;
   const ride=owner.summary.ride;
   panel.hidden=true;
   openTrip(t);
   const mapped=t.media.filter(hasMapPoint).length;
   const count=t.media.length;
   if(count){
    const summary=document.createElement('span');
    summary.className='stat';summary.textContent=mapped+' of '+count+' on the map';
    $('tripStats').append(summary)
   }
   const back=document.querySelector('.crumb');
   $('another').hidden=true;
   back.href=place(owner)?'#place/'+owner.id:ride&&id===ride.id?'#album/'+owner.id:'#trips';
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
    const a=document.createElement('a');a.id='rideStory';a.href='#album/'+ride.id;
    a.textContent='John’s coast-to-coast ride   ·   '+fmt(ride.miles)+' recorded miles across '+ride.days+' days on the bike →';
    $('detail').querySelector('.tripHero').after(a)
   }
   if(replay)viewer(t,true)
  }catch(e){
   if(n!==sequence)return;
   panel.hidden=false;$('detail').hidden=true;
   panel.innerHTML='<section class="shelf wait">This album couldn’t open. Refresh the page and try again. <a href="#trips">All adventures →</a></section>'
  }
 }
 function navigate(){
  ++sequence;pending?.abort();
  panel.hidden=true;
  const match=location.hash.match(/^#(place|album|seasons|replay)\/(c\d+(?:-[a-z0-9]+)?)$/);
  if(!match)return false;
  const [,mode,id]=match,owner=all.find(t=>t.id===id.split('-')[0]);
  if(!owner)return false;
  if(wide)setWide(false);
  for(const d of $all('dialog[open]'))d.close();
  current=Math.max(0,chapterIndex(owner));
  trip=null;selected=-1;focusPhoto=-1;filterPhotos=false;
  $('goMap').classList.remove('active');$('goTrips').classList.add('active');
  $('landing').hidden=$('detail').hidden=true;panel.hidden=false;
  document.title=owner.title+' · Fratamico Adventures';
  window.scrollTo({top:0,behavior:'instant'});
  if(place(owner)&&id===owner.id)showPlace(owner,mode==='seasons');
  else load(id,mode==='replay',sequence);
  return true
 }
 return {stamp,counts,scene,explore,navigate}
})();
