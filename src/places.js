// Use only provider embed URLs. Never put a pasted iframe or arbitrary URL in the page.
function highlightSource({youtube,powerpoint}){
 if(typeof youtube==='string'&&/^[\w-]{11}$/.test(youtube)&&!powerpoint){
  // YouTube rejects a file: parent with error 153. Only create the player on the web.
  if(!/^https?:$/.test(location.protocol))return {needsPreview:true,href:'https://www.youtube.com/watch?v='+youtube};
  return {src:'https://www.youtube-nocookie.com/embed/'+youtube+
   '?playsinline=1&origin='+encodeURIComponent(location.origin)}
 }
 if(!youtube&&typeof powerpoint==='string'){
  let url;
  try{url=new URL(powerpoint)}catch{return null}
  if(url.protocol!=='https:'||url.username||url.password||url.port)return null;
  const drive=url.hostname==='onedrive.live.com';
  const embed=drive&&/^\/embed\/?$/i.test(url.pathname)&&url.search;
  const office=(drive||url.hostname.endsWith('.sharepoint.com'))&&
   /\/doc\.aspx$/i.test(url.pathname)&&url.searchParams.get('action')==='embedview';
  if(embed||office)return {src:url.href,href:url.href}
 }
 return null
}
function tripHighlights(t){
 // Public map pins and local albums have different IDs. Use the trip's start month
 // to keep return visits separate, even if the local album numbers change.
 const rows=JSON.parse($('highlightFeed')?.textContent||'[]');
 const seen=new Set();
 const items=rows.filter(row=>row.trip===t.title&&row.month===t.date?.slice(0,7)).map(row=>{
  const key=row.youtube?'youtube:'+row.youtube:'powerpoint:'+row.powerpoint;
  if(seen.has(key))return '';
  const source=highlightSource(row);
  if(!source||!row.title)return '';
  seen.add(key);
  const title=esc(row.title),video=!!row.youtube;
  const square=video&&row.shape==='square';
  const player=source.needsPreview?
   `<div class="localFilm"><img loading="lazy" alt="" src="https://i.ytimg.com/vi/${row.youtube}/hqdefault.jpg"></div>`:
   `<iframe loading="lazy" src="${esc(source.src)}" title="${title}" referrerpolicy="strict-origin-when-cross-origin" allow="encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>`;
  return `<figure${square?' class="squareFilm"':''}>
   ${player}
   <figcaption>
   <span class="smallcaps"><i class="dash"></i>${video?'Video':'Slideshow'}</span>
   <h3>${title}</h3>
   ${source.needsPreview?`<a href="${esc(source.href)}" target="_blank" rel="noopener noreferrer">Watch video ↗</a>`:''}
   ${video?'':`<a href="${esc(source.href)}" target="_blank" rel="noopener noreferrer">Open in PowerPoint ↗</a>`}
  </figcaption></figure>`
 }).filter(Boolean);
 return items.length?`<section class="tripHighlights" aria-label="Trip highlights"><h2>Trip <i>highlights</i></h2><div class="${items.length>1?'filmGrid':'singleFilm'}">${items.join('')}</div></section>`:''
}

// A trip can have a named place long before its original GPS files arrive.
// Draw an offline regional inset from the same Natural Earth dots as the globe.
const insetImages=new WeakMap();
function placeCover(t){
 if(insetImages.has(t))return insetImages.get(t);
 const canvas=document.createElement('canvas'),w=canvas.width=720,h=canvas.height=480;
 const ctx=canvas.getContext('2d'),cx=w*.5,cy=h*.41;
 const themes=[['#102e37','#285c61','#9cd2c4'],['#142839','#385268','#afd8dd'],['#123b35','#466559','#d0d9af'],['#322838','#664044','#e6bc9b']];
 const tones=themes[Math.abs(Math.round(t.lat*5+t.lon*10))%themes.length];
 const shade=ctx.createLinearGradient(0,h,w,0);
 shade.addColorStop(0,tones[0]);shade.addColorStop(1,tones[1]);
 ctx.fillStyle=shade;ctx.fillRect(0,0,w,h);
 ctx.fillStyle=tones[2];ctx.globalAlpha=.52;ctx.beginPath();
 for(let j=0;j<geo.M;j++){
  const y=cy+(t.lat-(84-(j+.5)*144/geo.M))*8;
  if(y<0||y>h)continue;
  for(const i of geo.dots[j]){
   const x=cx+((i+.5)*360/geo.N-180-t.lon)*8;
   if(x<0||x>w)continue;
   ctx.moveTo(x+3.3,y);ctx.arc(x,y,3.3,0,Math.PI*2)
  }
 }
 ctx.fill();ctx.strokeStyle='#fff9de';ctx.globalAlpha=.24;
 for(const r of [36,90,170]){ctx.beginPath();ctx.arc(cx,cy,r,0,Math.PI*2);ctx.stroke()}
 ctx.globalAlpha=1;ctx.fillStyle='#ff794f';ctx.lineWidth=4;ctx.beginPath();ctx.arc(cx,cy,11,0,Math.PI*2);ctx.fill();ctx.stroke();
 const image=canvas.toDataURL('image/png');insetImages.set(t,image);return image
}
function showPlaceMap(t){
 mapPhotoChoice=null;
 const panel=$('placeMap'),group=fromGallery(t)?null:collectionFor(t);
 current=chapterIndex(t);trip=null;selected=-1;focusPhoto=-1;filterPhotos=false;
 $('landing').hidden=$('detail').hidden=true;
 const place=p=>[p.lat,p.lon];
 const others=tripIndex().filter(v=>v!==t&&!v.returns?.includes(t)).map(groupTrip)
  .sort((a,b)=>distance(place(a),place(t))-distance(place(b),place(t))).slice(0,4);
 const story={...(t.story||{})};
 if(typeof editorialIntro==='function')story.intro=editorialIntro(t)||story.intro;
 const maps='https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(t.title==='City to Shore'?'Ocean City, New Jersey':t.pin.join(','));
 panel.innerHTML=`<section class="areaHero"><div class="areaCopy">
  <a class="visitsBack" href="${group?visitsHash(group):fromGallery(t)?galleryHash():'#home'}">${icon('prev')} ${group?esc(group.title):fromGallery(t)?'All adventures':'World map'}</a>
  <p class="smallcaps">${esc([recurringLabel(t)||'Adventure',shortDate(t)].filter(Boolean).join(' · '))}</p>
  <h1 tabindex="-1">${esc(t.title)}</h1><p class="areaRegion">${esc(t.region)}</p>
  ${story.intro?'<p class="areaIntro">'+esc(story.intro)+'</p>':''}
  ${(story.stories||[]).filter(c=>!c.milestones).map(c=>'<h2>'+esc(c.title)+'</h2><p class="areaIntro">'+esc(c.body)+'</p>').join('')}
  <a class="mapOut" href="${esc(maps)}" target="_blank" rel="noopener noreferrer">Google Maps ↗</a>
  </div><div class="areaFrame"><div class="areaViewport">
  <img alt="" src="${esc(heroSrc(t))}"><svg role="img" aria-label="${esc(t.title)} area map"><g class="geoBase"></g><g class="geoNames"></g><g class="areaPin"></g></svg>
  <div id="areaPhotos" class="photoPins"></div>
  <button type="button" id="toggleAreaPhotos" class="photoSwitch" role="switch" aria-checked="false" aria-label="Photos on map" aria-controls="areaPhotos" hidden>${icon('photos')}Photos<span></span></button>
  <div class="mapControls"><button aria-label="Zoom in">+</button><button aria-label="Zoom out">−</button><button aria-label="Recenter map">${icon('map')}</button></div></div>
  ${TrailMap.controls}</div></section>
  ${(story.stories||[]).filter(c=>c.milestones).map(c=>cyclingStory(c,esc)).join('')}
  ${tripHighlights(t)}
  <section class="areaNext"><h2>More <i>adventures</i></h2><div>${others.map((v,i)=>`<button type="button" data-near="${i}"><span>${esc([v.region,shortDate(v)].filter(Boolean).join(' · '))}</span><strong>${esc(v.title)}</strong>${icon('next')}</button>`).join('')}</div></section>`;
 panel.hidden=false;
 panel.querySelectorAll('[data-near]').forEach(b=>b.onclick=()=>explore(others[Number(b.dataset.near)]));
 const area=panel.querySelector('.areaFrame'),svg=area.querySelector('svg'),buttons=area.querySelectorAll('.mapControls button');
 let zoom=1,x=0,y=0;
 function draw(){
  const w=svg.clientWidth,h=svg.clientHeight;
  if(!w||!h)return;
  const scale=Math.min(w,h)/2.8*zoom,cos=Math.cos(t.lat*rad);
  const project=([lat,lon])=>[w/2+x+(lon-t.lon)*cos*scale,h/2+y+(t.lat-lat)*scale];
  const inverse=(u,v)=>[t.lat+(h/2+y-v)/scale,t.lon+(u-w/2-x)/scale/cos];
  svg.setAttribute('viewBox','0 0 '+w+' '+h);
  svg.querySelector('.areaPin').innerHTML=`<g transform="translate(${w/2+x},${h/2+y})"><circle r="21" fill="#ff794f" opacity=".26"/><circle r="8" fill="#ff794f" stroke="#fffaf2" stroke-width="3"/></g>`;
  drawMapPhotos(t,project,w,h,[[w/2+x,h/2+y]]);
  if(allowBasemaps)TrailMap.update(area,TrailMap.viewport(w,h,project,inverse,true),geo.mt)
 }
 function scaleBy(factor){
  const value=clamp(zoom*factor,.125,128);x*=value/zoom;y*=value/zoom;zoom=value;draw()
 }
 buttons[0].onclick=()=>scaleBy(2);buttons[1].onclick=()=>scaleBy(.5);
 buttons[2].onclick=()=>{zoom=1;x=0;y=0;draw()};
 pan(svg,()=>true,(dx,dy)=>{x+=dx;y+=dy;draw()});
 panel.drawMap=draw;
 draw();panel.querySelector('h1').focus({preventScroll:true})
}

// Photo collections share the original route and regional map pages.
function openPhotoMap(t){
 if(t.visits)location.hash='places/'+encodeURIComponent(t.title);
 else go(t)
}
function showPhotoCollection(t){
 if(wide)setWide(false);
 for(const d of $all('dialog[open]'))d.close();
 trip=null;selected=-1;focusPhoto=-1;filterPhotos=false;
 current=chapterIndex(t);
 $('landing').hidden=$('detail').hidden=true;
 $('goMap').classList.remove('active');$('goTrips').classList.add('active');
 const panel=$('returnVisits'),group=fromGallery(t)?null:collectionFor(t),media=t.albumPhotos;
 const album={...t,cover:'',media};
 const videos=media.filter(m=>m.video).length,photos=media.length-videos;
 const filter=videos&&photos?`<div id="collectionFilter" role="radiogroup" aria-label="Show in gallery" aria-controls="collectionTiles">
  <label><input type="radio" name="collectionType" value="photos"><span>${icon('photos')}Photos <small>${photos}</small></span></label>
  <label><input type="radio" name="collectionType" value="videos"><span>${icon('play')}Videos <small>${videos}</small></span></label>
  <label><input type="radio" name="collectionType" value="both" checked><span>${icon('All')}Both</span></label>
 </div>`:'';
 panel.innerHTML=`<div class="tripHero"><img alt="" src="${esc(t.cover)}"><div class="heroCopy">
  <a class="visitsBack" href="${group?visitsHash(group):galleryHash()}">${icon('prev')}${group?esc(group.title):'All adventures'}</a>
  <div><div class="smallcaps">${esc([recurringLabel(t),t.region].filter(Boolean).join(' · '))}</div><h1 tabindex="-1">${esc(t.title)}</h1>
  <button class="btn line" id="openPhotoMap">${icon('map')}${t.visits?'View maps':'View map'}</button></div>
 </div></div>${typeof editorialIntroBlock==='function'?editorialIntroBlock(t):''}${t.featuredStory?cyclingStory(t.featuredStory,esc):''}${tripHighlights(t)}
 <section class="collectionPhotos"><div class="row collectionTitle"><h2>Trip <i>${filter?'gallery':videos?'videos':'photos'}</i></h2>${filter}</div><div id="collectionTiles" class="photoTiles">
 ${media.map((m,i)=>`<button class="foto" data-image="${i}" aria-label="Open ${m.video?'video':'photo'} ${i+1} · ${esc(m.title)}">${visual(m)}${m.video?'<span class="videoBadge">'+icon('play')+'</span>':''}<span class="albumLabel">${esc(m.title)} ${m.video?'':icon('expand')}</span></button>`).join('')}
 </div></section>`;
 panel.hidden=false;
 $('openPhotoMap').onclick=()=>openPhotoMap(t);
 const tiles=panel.querySelectorAll('[data-image]');
 function selectMedia(type){
  const visible=[];
  for(const tile of tiles){
   const item=media[+tile.dataset.image];
   tile.hidden=type!=='both'&&(type==='videos')!==!!item.video;
   if(tile.hidden)continue;
   const index=visible.length;
   visible.push(item);
   tile.onclick=()=>photo(album,index,visible)
  }
 }
 if(filter)$('collectionFilter').onchange=e=>selectMedia(e.target.value);
 selectMedia('both');
 panel.querySelector('h1').focus({preventScroll:true});
 document.title=t.title+' · Fratamico Adventures';
 window.scrollTo({top:0,behavior:'instant'})
}
