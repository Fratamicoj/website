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
 const others=tripIndex().filter(v=>v!==t).map(groupTrip)
  .sort((a,b)=>distance(place(a),place(t))-distance(place(b),place(t))).slice(0,4);
 const story=t.story||{};
 const maps='https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(t.title==='City to Shore'?'Ocean City, New Jersey':t.pin.join(','));
 panel.innerHTML=`<section class="areaHero"><div class="areaCopy">
  <a class="visitsBack" href="${group?visitsHash(group):fromGallery(t)?'#trips':'#home'}">${icon('prev')} ${group?esc(group.title):fromGallery(t)?'All adventures':'World map'}</a>
  <p class="smallcaps">${esc(['Adventure',shortDate(t)].filter(Boolean).join(' · '))}</p>
  <h1 tabindex="-1">${esc(t.title)}</h1><p class="areaRegion">${esc(t.region)}</p>
  ${story.intro?'<p class="areaIntro">'+esc(story.intro)+'</p>':''}
  ${(story.stories||[]).map(c=>'<h2>'+esc(c.title)+'</h2><p class="areaIntro">'+esc(c.body)+'</p>').join('')}
  <a class="mapOut" href="${esc(maps)}" target="_blank" rel="noopener noreferrer">Google Maps ↗</a>
  </div><div class="areaFrame"><div class="areaViewport">
  <img alt="" src="${esc(heroSrc(t))}"><svg role="img" aria-label="${esc(t.title)} area map"><g class="geoBase"></g><g class="geoNames"></g><g class="areaPin"></g></svg>
  <div id="areaPhotos" class="photoPins"></div>
  <button type="button" id="toggleAreaPhotos" class="photoSwitch" role="switch" aria-checked="false" aria-label="Photos on map" aria-controls="areaPhotos" hidden>${icon('photos')}Photos<span></span></button>
  <div class="mapControls"><button aria-label="Zoom in">+</button><button aria-label="Zoom out">−</button><button aria-label="Recenter map">${icon('map')}</button></div></div>
  ${TrailMap.controls}</div></section>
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
 panel.innerHTML=`<div class="tripHero"><img alt="" src="${esc(t.cover)}"><div class="heroCopy">
  <a class="visitsBack" href="${group?visitsHash(group):'#trips'}">${icon('prev')}${group?esc(group.title):'All adventures'}</a>
  <div><div class="smallcaps">${esc(t.region)}</div><h1 tabindex="-1">${esc(t.title)}</h1>
  <button class="btn line" id="openPhotoMap">${icon('map')}${t.visits?'View maps':'View map'}</button></div>
 </div></div><section class="collectionPhotos"><h2>Trip <i>photos</i></h2><div class="photoTiles">
 ${media.map((m,i)=>`<button class="foto" data-image="${i}" aria-label="Open photo ${i+1} · ${esc(m.title)}">${visual(m)}<span class="albumLabel">${esc(m.title)} ${icon('expand')}</span></button>`).join('')}
 </div></section>`;
 panel.hidden=false;
 $('openPhotoMap').onclick=()=>openPhotoMap(t);
 panel.querySelectorAll('[data-image]').forEach(b=>b.onclick=()=>photo(album,+b.dataset.image));
 panel.querySelector('h1').focus({preventScroll:true});
 document.title=t.title+' · Fratamico Adventures';
 window.scrollTo({top:0,behavior:'instant'})
}
