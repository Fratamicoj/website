
let mapZoom=1,panX=0,panY=0,filterPhotos=false,focusPhoto=-1;
let minMapZoom=1/16,mapFrame=0;
const maxMapZoom=12;
function extent(points){
 let s=90,n=-90,w=180,e=-180;
 for(let [lat,lon] of points){s=Math.min(lat,s);n=Math.max(lat,n);w=Math.min(lon,w);e=Math.max(lon,e)}
 return {s,n,w,e}
}
function projector(t,w,h){
 const island=(t.id==='corsica'&&t.demo)||t.backdrop==='corsica';
 const mm=(t.id==='mammoth'&&t.demo)||t.backdrop==='mammoth';
 const points=selected<0?t.points:t.routes[selected].points;
 let {s,n,e,w:west}=extent(points);
 if(island&&selected<0){s=Math.min(s,41.325);n=Math.max(n,43.03);west=Math.min(west,8.53);e=Math.max(e,9.57)}
 let lat0=(s+n)/2,lon0=(e+west)/2,ratio=Math.cos(lat0*rad);
 const fitScale=Math.min((w-(w<480?80:162))/(Math.max(e-west,.00001)*ratio),(h-(island&&selected<0?39:106))/Math.max(n-s,.00001));
 // Show the surrounding region without repeating the world on long trips.
 minMapZoom=clamp(w/(360*ratio*fitScale),1/16,1);
 mapZoom=Math.max(mapZoom,minMapZoom);
 const scale=fitScale*mapZoom;
 const project=p=>[w/2+panX+(p[1]-lon0)*ratio*scale,h/2+panY+(lat0-p[0])*scale];
 const path=(pts,swap=false)=>{let d='';const step=Math.ceil(pts.length/8000);for(let i=0;i<pts.length;i++){if(i%step!==0&&i!==pts.length-1)continue;let p=pts[i],[x,y]=project(swap?[p[1],p[0]]:p);d+=(i?'L':'M')+round(x)+' '+round(y)}return d};
 const inverse=(x,y)=>[lat0-(y-h/2-panY)/scale,lon0+(x-w/2-panX)/(scale*ratio)];
 return {project,inverse,scale,ratio,path,island,mm}
}
// Keep nearby route numbers separate, with a short line back to each track.
function routeBadge(r,project,placed,w,h,radius){
 const gap=radius*2+5;
 function available(x,y){
  return x>radius+2&&x<w-radius-2&&y>radius+2&&y<h-radius-2&&
   !(x<65&&y<145)&&!(x>w-62&&y<68)&&!(x<128&&y>h-54)&&!(x>w-164&&y>h-76)&&
   placed.every(([u,v])=>Math.max(Math.abs(x-u),Math.abs(y-v))>=gap)
 }
 const points=[.52,.32,.72,.14,.88,.02,.98].map(f=>project(byDistance(r.points,r.dist,f)));
 // Leave the trail visible even when two outings follow the same path.
 const d=radius+12;
 const offsets=[[d,-d],[-d,d],[d,d],[-d,-d],[d,0],[-d,0],[0,-d],[0,d]];
 for(const [a,b] of points.slice(0,5)){
  if(a<0||a>w||b<0||b>h)continue;
  for(const [dx,dy] of offsets){
   const x=a+dx,y=b+dy;
   if(available(x,y)&&points.every(([u,v])=>Math.hypot(x-u,y-v)>radius+7))return [a,b,dx,dy]
  }
 }
 for(const [x,y] of points)if(available(x,y))return [x,y,0,0];
 // In a dense group, still reveal this number when its line or row is highlighted.
 return [...points[0],0,0,true]
}
// Photo visibility is independent of the zoom, route selection, and gallery filter.
let mapPhotoChoice=null;
// An outing can be known even when none of its photos can be placed along the track.
// Keep those thumbnails in a strip at the edge of the map, separate from GPS pins.
function mapPhotoStrip(layer,t,route,hosted){
 const byRoute=!hosted&&route<0&&t.routes.length>1;
 const entries=hosted?t.media:byRoute?t.routes.flatMap(r=>{
  const cover=r.media.find(m=>!m.video)||r.media[0];
  return cover?[cover]:[]
 }):t.routes[Math.max(0,route)]?.media||[];
 if(!entries.length)return;
 const label=byRoute?'Photos by route':hosted?'Trip photos':'Route photos';
 const buttons=entries.map((m,i)=>{
  const n=m.routeIndex;
  const title=byRoute?'View route '+(n+1)+' · '+t.routes[n].title:m.title;
  const badge=byRoute?'<b>'+(n+1)+'</b>':m.video?icon('play'):'';
  return `<button type="button" ${byRoute?'data-leg="'+n+'"':'data-index="'+(hosted?i:m.albumIndex)+'"'} aria-label="${esc(title)}" title="${esc(title)}">${visual(m)}${badge}</button>`
 }).join('');
 layer.innerHTML=`<div class="mapStrip" role="group" aria-label="${label}">
  <button type="button" aria-label="Scroll photos left">${icon('prev')}</button>
  <div>${buttons}</div>
  <button type="button" aria-label="Scroll photos right">${icon('next')}</button>
 </div>`;
 const strip=layer.querySelector('.mapStrip');
 const [prev,rail,next]=strip.children;
 strip.onpointerdown=strip.onwheel=e=>e.stopPropagation();
 rail.querySelectorAll('button').forEach(b=>{
  if(byRoute){
   bindRouteHighlight(b);
   b.onclick=()=>{choose(+b.dataset.leg);$('toggleRoutePhotos').focus({preventScroll:true})}
  }else b.onclick=()=>photo(t,+b.dataset.index)
 });
 function sync(){
  prev.disabled=rail.scrollLeft<1;
  next.disabled=rail.scrollLeft+rail.clientWidth>=rail.scrollWidth-1
 }
 prev.hidden=next.hidden=true;
 if(rail.scrollWidth>rail.clientWidth){
  prev.hidden=next.hidden=false;
  prev.onclick=()=>rail.scrollBy({left:-rail.clientWidth});
  next.onclick=()=>rail.scrollBy({left:rail.clientWidth});
  rail.onscroll=sync;
  sync()
 }
}
function drawMapPhotos(t,project,w,h,placed,route=-1,focus=-1){
 const area=t.placeOnly,small=w<510;
 const layer=$(area?'areaPhotos':'routePhotos'),toggle=$(area?'toggleAreaPhotos':'toggleRoutePhotos');
 const overview=area||(route<0&&t.routes.length>1);
 // The hosted gallery has photo GPS but no assignment to a particular outing.
 const hosted=!!t.albumPhotos&&!t.media?.length;
 const album=hosted?{...t,cover:'',media:t.albumPhotos}:t;
 const pins=[];
 let hasLocations=false;
 for(const [i,m] of album.media.entries()){
  let point;
  if(hosted){
   if((route>=0&&t.routes.length>1)||!valid([m.lat,m.lon]))continue;
   point=[+m.lat,+m.lon]
  }else{
   const r=t.routes[m.routeIndex];
   if(!r||(route>=0&&m.routeIndex!==route)||!hasMapPoint(m))continue;
   // On repeated passes there may be a location without a unique replay moment.
   point=m.at==null?[+m.lat,+m.lon]:byDistance(r.points,r.dist,clamp((m.at-r.start)/(r.end-r.start||1)))
  }
  hasLocations=true;
  const [x,y]=project(point);
  if(x>=3&&x<=w-3&&y>=3&&y<=h-3)pins.push({x,y,i})
 }
 // Panning away from actual pins must not turn them into a route strip.
 const strip=!hasLocations&&(hosted?album.media.length&&(route<0||t.routes.length===1)
  :route<0?t.routes.some(r=>r.media.length):t.routes[route]?.media.length);
 const reuse=strip&&layer.stripTrip===t&&layer.stripRoute===route&&layer.stripWidth===w;
 if(!reuse)layer.innerHTML='';
 layer.stripTrip=strip?t:null;layer.stripRoute=route;layer.stripWidth=w;
 toggle.hidden=!pins.length&&!strip;
 if(toggle.hidden){toggle.onclick=null;layer.hidden=true;toggle.setAttribute('aria-checked','false');return}
 layer.classList.toggle('compact',small);
 const routeLines=area?null:$('routePhotoLines');
 let visible=mapPhotoChoice??!overview;
 function show(){
  toggle.setAttribute('aria-checked',String(visible));
  layer.hidden=!visible;
  if(routeLines)routeLines.style.display=visible?'':'none';
  if(!visible||layer.innerHTML)return;
  if(strip){mapPhotoStrip(layer,album,route,hosted);return}
  const size=small?44:56,edge=size/2+7;
  const limit=overview?(small?3:6):(small?6:10);
  const occupied=[];
  let lines='',buttons='';
  // Include both ends of the visible journey before filling gaps. Keep album indices intact.
  const ordered=new Set(pins.filter(p=>p.i===focus));
  function spread(group){
   if(!group.length)return;
   for(let j=0;j<limit;j++)ordered.add(group[Math.round(j*(group.length-1)/(limit-1))]);
   for(const pin of group)ordered.add(pin)
  }
  if(overview){
   spread(pins.filter(p=>!album.media[p.i].video));
   spread(pins.filter(p=>album.media[p.i].video))
  }else spread(pins);
  function available(left,top){
   if(left<edge||left>w-edge||top<edge||top>h-edge)return false;
   if(left>w-154-edge&&top>h-66-edge)return false;
   if(area){
    if(left>w-65-edge&&top<145+edge)return false
   }else if((left<60+edge&&top<130+edge)||(left>w-50-edge&&top<60+edge)||(left<120+edge&&top>h-48-edge))return false;
   if(placed.some(([a,b])=>Math.abs(a-left)<edge+15&&Math.abs(b-top)<edge+15))return false;
   return !occupied.some(p=>Math.abs(left-p.left)<size+9&&Math.abs(top-p.top)<size+9)
  }
  function add({x,y,i},left,top){
   occupied.push({x,y,left,top});
   const m=album.media[i];
   lines+=`<path d="M${x} ${y}L${left} ${top}" stroke="${area?'#fff9ec':'#253a33'}" stroke-width="1.5"/><circle cx="${x}" cy="${y}" r="5" fill="#cf4b28" stroke="white" stroke-width="2"/>`;
   buttons+=`<button type="button" class="geoPhoto" data-index="${i}" style="left:${left}px;top:${top}px" ${i===focus?'aria-current="true" ':''}aria-label="${esc(m.title)}" title="${esc(m.title)}">${visual(m)}</button>`
  }
  // Route numbers can fill the entire band beside a long ride. Search outward
  // for each stop, moving only the thumbnail and keeping the anchor on the map.
  const offsets=[];
  const directions=[[0,-1],[0,1],[1,-.5],[-1,-.5],[1,.6],[-1,.6],[1,0],[-1,0],[.5,-1],[-.5,-1],[.5,1],[-.5,1]];
  for(const d of [size+10,size*1.55,size*1.9]){
   for(const [dx,dy] of directions)offsets.push([d*dx,d*dy])
  }
  for(const pin of ordered){
   if(occupied.length>=limit)break;
   const {x,y}=pin;
   if(occupied.some(p=>Math.hypot(x-p.x,y-p.y)<(overview?size:12)))continue;
   for(const [dx,dy] of offsets){
    const left=x+dx,top=y+dy;
    if(available(left,top)){add(pin,left,top);break}
   }
  }
  // A dense overview can have no room immediately beside any of its stops.
  if(!occupied.length){
   const pin=ordered.values().next().value;
   let nearest=Infinity,position;
   for(let a=edge;a<=w-edge;a+=12)for(let b=edge;b<=h-edge;b+=12){
    const d=Math.hypot(pin.x-a,pin.y-b);
    if(d>edge&&d<nearest&&available(a,b)){nearest=d;position=[a,b]}
   }
   if(position)add(pin,...position)
  }
  // Draw the connectors beneath the route numbers so the digits stay legible.
  if(routeLines)routeLines.innerHTML=lines;
  layer.innerHTML=routeLines?buttons:`<svg aria-hidden="true">${lines}</svg>${buttons}`;
  layer.querySelectorAll('.geoPhoto').forEach(b=>b.onclick=()=>photo(album,+b.dataset.index))
 }
 toggle.onclick=()=>{mapPhotoChoice=visible=!visible;show()};
 show()
}
function makeMap(){
 if(!trip||$('detail').hidden)return;
 const t=trip,layer=$('geoLayer'),w=layer.clientWidth,h=layer.clientHeight;
 if(!w||!h)return;
 const {project,inverse,scale,ratio,path,island,mm}=projector(t,w,h);
 $('routeMinus').disabled=mapZoom<=minMapZoom;
 $('routePlus').disabled=mapZoom>=maxMapZoom;
 const small=w<510;
 const live=allowBasemaps;
 const host=$('mapColumn');
 if(live&&!$('localMapTools').innerHTML)$('localMapTools').innerHTML=TrailMap.controls;
 let base='',text='',geometry='',hits='',leaders='',markers='',tagHits='';
 let fill=live?'#eef0e6':island?'#cce4e9':mm?'#ecf2f4':'#f0f2e9';
 const parts=t.routes;
 $('mapPanel').classList.toggle('isle',island&&!live);
 function word(name,pos,side='middle',size=13,cls=''){
  const [x,y]=pos;
  if(x<6||x>w-6||y<8||y>h-5)return '';
  let start=side==='middle'?x-name.length*size*.26:side==='end'?x-name.length*size*.54:x;
  if(start<3||start+name.length*size*.53>w-3){side=x<w/2?'start':'end'}
  return `<text x="${x}" y="${y}" dy=".34em" text-anchor="${side}" font-size="${size}" fill="#233f3a" stroke="#fffdf0" stroke-width="3.4" stroke-linejoin="round" paint-order="stroke" font-weight="600" ${cls}>${esc(name)}</text>`
 }
 if(island&&!live){
  const land=geo.corsica.map(r=>path(r,true)+'Z').join('');
  const [x,y]=project([43.074,8.365]);
  base=`<defs><clipPath id="coast"><path d="${land}"/></clipPath>
  <radialGradient id="sea" cx="48%" cy="44%" r="73%"><stop stop-color="#247b7b"/><stop offset=".53" stop-color="#14525b"/><stop offset="1" stop-color="#0b303e"/></radialGradient>
  <linearGradient id="lime" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#d7e6bb"/><stop offset="1" stop-color="#e4d29a"/></linearGradient>
  </defs>
   <rect width="${w}" height="${h}" fill="url(#sea)"/>
   ${[210,152,105,72,43,24,12,5].map((width,k)=>`<path d="${land}" fill="none" stroke="#86ebe0" stroke-opacity="${.025+k*.007}" stroke-width="${width}" stroke-linejoin="round"/>`).join('')}
   <path d="${land}" fill="url(#lime)" stroke="#e5e5cd" stroke-width="2.5" stroke-linejoin="round"/>
   <g clip-path="url(#coast)"><image href="${geo.terrain}" x="${x}" y="${y}" width="${1.421*ratio*scale}" height="${1.786*scale}" preserveAspectRatio="none" style="filter:saturate(.49) contrast(1.23);opacity:.8"/></g>
   <path d="${land}" fill="none" stroke="#dddfc4" stroke-width=".8"/>`;

  if(!small&&selected<0&&mapZoom===1){
   base+=`<g fill="#caf0ed" opacity=".71" font-size="15" font-family="Georgia" font-style="italic" text-anchor="middle" letter-spacing="1.1"><text x="${w*.17}" y="${h*.6}" transform="rotate(-12 ${w*.17} ${h*.6})">Mediterranean Sea</text><text x="${w*.845}" y="${h*.37}">Tyrrhenian Sea</text></g>`
  }
  const towns=[['Bastia',42.674,9.444,1,-4],['Calvi',42.56,8.757,-1,-6],['Ajaccio',41.927,8.741,-1,6],['Porto-Vecchio',41.595,9.275,1,6],['Corte',42.306,9.15,-1,2],['Porto',42.266,8.697,-1,-5],['Aléria',42.103,9.515,1,-13],['Bonifacio',41.39,9.16,-1,1],['Piana',42.239,8.636,-1,6],['Vizzavona',42.128,9.135,-1,1],['Ghisonaccia',42.016,9.404,1,3]];
  for(let [i,[name,a,b,side,dy]] of towns.entries()){
   if((i===4&&small&&selected<0&&mapZoom<1.6)||(i===6&&selected===-1&&mapZoom<1.7)||(i>=8&&selected===-1&&mapZoom<1.7)||(small&&i>4&&selected===-1&&mapZoom<1.7))continue;
   if(i===5&&mapZoom>=1.7)dy=-10;
   if(selected>=0&&i===0)dy=-12;
   if(selected===2&&i===5)dy=-4;
   const [u,v]=project([a,b]),major=i<4;
   if(u<0||u>w||v<0||v>h)continue;
   const size=major?(small?12:14):12;
   let align=side>0?'start':'end';
   let X=u+side*10,Y=v+dy;
   if(side===1&&X+name.length*size*.55>w-4){X=u-9;align='end'}
   if(side===-1&&X-name.length*size*.55<4){X=u+9;align='start'}
   text+=`<circle cx="${u}" cy="${v}" r="${major?4.6:3.2}" fill="#233f39" stroke="#fff" stroke-width="1.6"/>`+word(name,[X,Y],align,size)
  }
 }else{
  const space=small?38:52;
  let gr='';
  for(let i=panX%space;i<w;i+=space)gr+=`M${i} 0V${h}`;
  for(let i=panY%space;i<h;i+=space)gr+=`M0 ${i}H${w}`;
  base=`<path d="${gr}" stroke="#62877b" stroke-opacity=".105" fill="none"/>`;
  if(mm&&!live){
   base+=`<g stroke="#a8bdcc" stroke-width="1.4" fill="none">${geo.mt.map(a=>`<path d="${path(a[1])}"/>`).join('')}</g>`;
   for(let [name,a,b] of [['Main Lodge',37.6506,-119.036],['Canyon Lodge',37.645,-119.002],['Summit',37.6304,-119.034],['Eagle Lodge',37.6366,-118.99]]){
    let [x,y]=project([a,b]);text+=word(name,[x,y-15],'middle',12)
   }
  }else{
   const places={
    'mont-blanc':[['Les Houches',45.89,6.797],['Courmayeur',45.792,6.97],['Chamonix',45.925,6.87],['Mont Blanc',45.833,6.865],['Champex-Lac',46.029,7.116]],
    'milford':[['Sandfly Point',-44.684,167.903],['Lake Te Anau',-44.9,167.89],['Mackinnon Pass',-44.795,167.77]],
    'patagonia':[['Las Torres',-50.945,-72.95],['Paine Grande',-51.07,-73.093],['Lago Grey',-50.99,-73.176]],
    'fuji':[['Mount Fuji',35.361,138.727],['Gotemba Trail',35.344,138.756]],
    'dolomites':[['Passo Rolle',46.296,11.787],['Lake Fedaia',46.45,11.87]],
    'zermatt':[['Stellisee',46.013,7.8],['Grindjisee',46.012,7.79],['Sunnegga',46.017,7.769]]
   };
   for(const [name,a,b] of (live?[]:places[t.backdrop||t.id]||[])){const [x,y]=project([a,b]);text+=word(name,[x,y-15],'middle',12)}
   if(!t.demo){
    let p=(selected<0?t:parts[selected]).points,first=project(p[0]),last=project(p.at(-1));
    text+=word('Start',[first[0],first[1]-19]);
    if(Math.hypot(first[0]-last[0],first[1]-last[1])>35)text+=word('Finish',[last[0],last[1]+19])
   }
  }
 }
 const placed=[];
 const order=parts.map((_,i)=>i).sort((a,b)=>Number(a===selected)-Number(b===selected));
 for(let i of order){
  const r=parts[i],d=path(r.points),thick=small?3.75:4.8;
  // Keep hit targets fixed when a line or its number moves to the front.
  geometry+=`<g class="trace" data-leg="${i}"><path class="casing" d="${d}" stroke="white" stroke-width="${thick+3}"/><path class="colored" d="${d}" stroke="currentColor" stroke-width="${thick}"/></g>`;
  hits+=`<path class="routeHit" data-leg="${i}" d="${d}" role="button" tabindex="0" aria-label="${esc(r.title)}"><title>${esc(r.title)} · ${fmtMile(r,1)}</title></path>`;
  if(selected===-1&&parts.length>1){
   const radius=small?12:14;
   let [a,b,dx,dy,crowded]=routeBadge(r,project,placed,w,h,radius);
   if(island&&t.demo){
    [a,b]=project(byDistance(r.points,r.dist,[.47,.58,.29][i]));
    dx=(i===0?1:-1)*(small?(i===1?29:33):53);dy=i===1?(small?-29:10):0;
    if(a+dx>w-16||a+dx<16)dx=0;
    crowded=false
   }
   if(!crowded)placed.push([a+dx,b+dy]);
   if(dx||dy)leaders+=`<path class="leader" data-leg="${i}" d="M${a} ${b}l${dx} ${dy}" stroke="currentColor" stroke-width="1.8"/>`;
   const box=`width="${radius*2}" height="${radius*2}" rx="${radius*.45}"`;
   markers+=`<g class="tag" data-leg="${i}"${crowded?' data-crowded':''} transform="translate(${a},${b})"><rect x="${dx-radius}" y="${dy-radius}" ${box} stroke="white" stroke-width="2.5" fill="currentColor"/><text x="${dx}" y="${dy}" dy=".35em" fill="white" text-anchor="middle" font-size="${i>=99?11:13}" font-weight="700">${i+1}</text></g>`;
   if(!crowded)tagHits+=`<rect class="tagHit" data-leg="${i}" x="${a+dx-radius}" y="${b+dy-radius}" ${box} fill="transparent" aria-hidden="true"/>`
  }
 }
 layer.innerHTML=`<svg viewBox="0 0 ${w} ${h}" xmlns="http://www.w3.org/2000/svg" aria-label="Interactive route map of ${esc(t.title)}"><rect width="${w}" height="${h}" fill="${fill}"/>${base}<g class="geoBase" pointer-events="none"></g><g class="geoNames" pointer-events="none"></g><g pointer-events="none">${text}</g>
 <g pointer-events="none" aria-hidden="true" fill="none" stroke-linecap="round" stroke-linejoin="round">${leaders}${geometry}</g>
 <g fill="none" stroke="transparent" stroke-width="21" stroke-linecap="round" pointer-events="stroke">${hits}</g>
 <g id="routePhotoLines" pointer-events="none" aria-hidden="true"></g>
 <g pointer-events="none" aria-hidden="true">${markers}</g>${tagHits}</svg>`;
 if(live)TrailMap.update(host,TrailMap.viewport(w,h,project,inverse),geo.mt);
 let unit=scale/69.094,feet=unit>95;
 const q=feet?unit/5280:unit;
 let val=[.01,.02,.05,.1,.2,.5,1,2,5,10,20,50,100,200,500,1000,2000,5000,10000,25000].filter(n=>n*q<95).at(-1)??.01;
 $('scale').style.width=(q*val)+'px';$('scale').textContent=val+(feet?' ft':' mi');
 $all('#geoLayer .routeHit,#geoLayer .tagHit').forEach(g=>{
  const i=+g.dataset.leg;g.onclick=()=>choose(i);
  g.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();choose(i)}};
  bindRouteHighlight(g)
 });
 highlightRoute();
 drawMapPhotos(t,project,w,h,placed,selected,focusPhoto)
}
let pointedRoute=null,focusedRoute=null;
function bindRouteHighlight(el){
 el.onmouseenter=()=>{pointedRoute=el;highlightRoute()};
 el.onmouseleave=()=>{if(pointedRoute===el){pointedRoute=null;highlightRoute()}};
 el.onfocus=()=>{if(el.matches(':focus-visible')){pointedRoute=null;focusedRoute=el;highlightRoute()}};
 el.onblur=()=>{if(focusedRoute===el){focusedRoute=null;highlightRoute()}}
}
function highlightRoute(){
 // A redraw replaces the SVG, but a hovered or focused list row may still be live.
 if(!pointedRoute?.isConnected)pointedRoute=null;
 if(!focusedRoute?.isConnected)focusedRoute=null;
 const target=pointedRoute||focusedRoute;
 const i=target?Number(target.dataset.leg):selected;
 $('geoLayer').classList.toggle('emphasis',i>=0);
 $all('[data-leg].hovered').forEach(el=>el.classList.remove('hovered'));
 if(i<0)return;
 $all('[data-leg="'+i+'"]').forEach(el=>{
  el.classList.add('hovered');
  if(el.matches('.trace,.tag')&&el.nextElementSibling)el.parentNode.append(el)
 })
}
const routePanel=$('mapPanel');
function redrawMap(){
 if(!mapFrame)mapFrame=requestAnimationFrame(()=>{mapFrame=0;makeMap()})
}
function zoomMap(factor,x=0,y=0){
 const z=clamp(mapZoom*factor,minMapZoom,maxMapZoom);
 if(z===mapZoom)return false;
 const ratio=z/mapZoom;
 mapZoom=z;
 // Zoom out from a fresh overview centrally, but keep a panned view under the pointer.
 if(z>1||panX||panY){
  panX=x+(panX-x)*ratio;panY=y+(panY-y)*ratio
 }
 redrawMap();
 return true
}
routePanel.addEventListener('wheel',e=>{
 if(!e.deltaY||e.defaultPrevented)return;
 const rect=routePanel.getBoundingClientRect();
 const unit=e.deltaMode===1?16:e.deltaMode===2?rect.height:1;
 const delta=clamp(e.deltaY*unit*(e.ctrlKey?3:1),-200,200);
 const changed=zoomMap(Math.exp(-delta/300),e.clientX-rect.left-rect.width/2,e.clientY-rect.top-rect.height/2);
 // Let regular page scrolling resume at either zoom limit.
 if(changed||e.ctrlKey)e.preventDefault()
},{passive:false});
$('routePlus').onclick=()=>zoomMap(1.48);$('routeMinus').onclick=()=>zoomMap(1/1.48);
$('fit').onclick=$('seeAll').onclick=()=>choose(-1);
pan(routePanel,()=>true,(dx,dy)=>{
 panX+=dx;panY+=dy;redrawMap()
});
function visual(m){
 const src=esc(m.thumb||m.src);
 return m.video&&!m.thumb?`<video preload="metadata" muted playsinline src="${src}#t=0.1"></video>`:`<img src="${src}" alt="${esc(m.title)}" loading="lazy">`
}
function album(){
 const t=trip,byRoute=filterPhotos&&selected>=0;
 const entries=t.media.map((m,i)=>[m,i]).filter(([m])=>!byRoute||m.routeIndex===selected);
 const videos=entries.filter(([m])=>m.video).length,photos=entries.length-videos;
 const mixed=photos>0&&videos>0;
 $('photoHeading').innerHTML=(byRoute?'Route':'Trip')+' <i>'+(mixed?'gallery':videos?'videos':'photos')+'</i>';
 $('allPics').hidden=!byRoute;
 $('mediaFilter').hidden=!mixed;
 $('photoCount').textContent=photos;
 $('videoCount').textContent=videos;
 $('album').innerHTML=entries.map(([m,i])=>{
  const badge=m.video?'<span class="videoBadge">'+icon('play')+'</span>':'';
  return `<button class="foto" data-index="${i}" aria-label="Open ${m.video?'video':'photo'} · ${esc(m.title)}">${visual(m)}${badge}<span class="albumLabel">${esc(m.title)} ${m.video?'':icon('expand')}</span></button>`
 }).join('');
 if(!entries.length)$('album').textContent=byRoute?'No photos pinned to this route.':'No photos yet.';
 // Keep thumbnails mounted when switching formats. The viewer follows the visible
 // selection while each tile retains its index in the complete album.
 const tiles=$all('#album .foto');
 function applyFilter(){
  const onlyPhotos=mixed&&$('showPhotos').checked,onlyVideos=mixed&&$('showVideos').checked;
  const visible=[];
  for(const tile of tiles){
   const m=t.media[+tile.dataset.index];
   tile.hidden=m.video?onlyPhotos:onlyVideos;
   if(tile.hidden)continue;
   const position=visible.length;
   visible.push(m);
   tile.onclick=()=>photo(t,position,visible)
  }
  const unit=onlyPhotos||!videos?'photo':onlyVideos||!photos?'video':'item';
  $('albumTotal').textContent=human(visible.length,unit)
 }
 $('mediaFilter').onchange=applyFilter;
 applyFilter()
}
function visitRoute(next){
 const hash=location.hash;
 // The viewer already has its own entry. "Show on map" takes its place.
 if(photoPath(hash)){replaceHash(next);return}
 const view={map:trip.mapLink,top:window.scrollY,list:$('legList').scrollTop};
 const state=history.state;
 try{
  history.replaceState({...state,routeView:{...view,hash,mapZoom,panX,panY,focusPhoto}},'',hash);
  history.pushState({...state,routeView:{...view,hash:next}},'',next)
 }catch{location.hash=next}
}
function syncRouteView(){
 // Reuse the loaded adventure on Back and Forward, including its gallery controls.
 const view=history.state?.routeView;
 if(!view||view.map!==trip?.mapLink||view.hash!==location.hash)return false;
 for(const d of $all('dialog[open]'))d.close();
 choose(trip.routeLinks.indexOf(view.hash),view.focusPhoto);
 if(view.mapZoom!=null&&(view.mapZoom!==1||view.panX||view.panY)){
  mapZoom=view.mapZoom;panX=view.panX;panY=view.panY;
  makeMap()
 }
 $('legList').scrollTop=view.list;
 window.scrollTo({top:view.top,behavior:'instant'});
 return true
}
function choose(i,j=-1){
 const t=trip;
 if(t.routeLinks&&(i>=0||mapPath(location.hash)?.[2])){
  const next=t.routeLinks[i]||t.mapLink;
  if(next!==pageHash())visitRoute(next)
 }
 if(j>=0&&hasMapPoint(t.media[j]))mapPhotoChoice=true;
 selected=i;focusPhoto=j;mapZoom=1;panX=panY=0;filterPhotos=i>=0&&t.routes.length>1;
 const r=t.routes[selected],active=r||t;
 $('routeFile').textContent=r?'Download route GPX':'Download trip GPX';
 $('tripNote').textContent=t.temporary?'Session only. Save the HTML to keep this trip.':t.demo?(t.id==='corsica'?'Bikemap GPX tracks · Example photos':t.id==='mammoth'?'Piste data © OpenStreetMap contributors · Example photos':'Published GPX track · Example photos'):'';
 if(t.notes)$('tripNote').textContent=[t.notes[i],t.credit].filter(Boolean).join('\n\n');
 $('downloadHere').hidden=!t.local;$('downloadHere').onclick=()=>saveOffline(t);
 $('legCount').textContent=r?({Skiing:'Run ',Cycling:'Ride ',Hiking:'Hike ',Running:'Run '}[r.kind]||'Route ')+(selected+1)+' of '+t.routes.length:routeCount(t)+' · '+fmtMile(t,1);
 $('seeAll').hidden=!r;
 $('legList').innerHTML=t.routes.map((s,n)=>{
 const im=s.media.find(m=>!m.video);
 return `<button class="leg" data-leg="${n}" aria-pressed="${n===i}"><span class="legPhoto"><img loading="lazy" alt="" src="${esc(im?.thumb||im?.src||heroSrc(t))}"><i>${n+1}</i></span><span class="legText"><strong>${esc(s.title)}</strong><small>${fmtMile(s,1)} <em></em> ${mediaCount(s)}</small></span>${icon('next')}</button>`
 }).join('');
 $all('.leg[data-leg]').forEach((b,n)=>{b.onclick=()=>choose(i===n?-1:n);bindRouteHighlight(b)});
 $('replayLabel').textContent=r?'Replay '+activityUnit(r):'Replay trip';
 $('replay').onclick=()=>viewer(active,true);
 const panel=$('highlight'),gallery=active.media.some(m=>m.video)?'gallery':'photos';
 if(r){
  panel.innerHTML=`<div class="strip">${r.media.slice(0,3).map((m,i)=>`<button aria-label="${esc(m.title)}" data-j="${i}">${visual(m)}</button>`).join('')}</div><div class="row"><button class="btn line" id="showDetails">${icon('route')} Route details</button>${r.media.length?'<button class="under" id="scrollPics">See '+gallery+'</button>':''}</div>`;
  $all('#highlight .strip button').forEach((b,k)=>b.onclick=()=>photo(t,r.media[k].albumIndex));
  $('showDetails').onclick=()=>viewer(r,false);
  if($('scrollPics'))$('scrollPics').onclick=()=>{$('photoHeading').scrollIntoView({block:'start',behavior:'smooth'})};
 }else{
  panel.innerHTML=`<div class="row"><button class="under" id="browseAll">${icon("photos")} View ${gallery}</button></div>`;
  $('browseAll').onclick=()=>$('photoHeading').scrollIntoView({block:'start'})
 }
 makeMap();album()
}
$('allPics').onclick=()=>{filterPhotos=false;album()};
function routeLinks(routes,base){
 const used=new Set();
 return routes.map(r=>{
  const name=albumSlug(r.title);
  let key=name,n=2;
  while(used.has(key))key=name+'_'+n++;
  used.add(key);
  return base+'/'+key
 })
}
function scrollToRoutes(){
 $('routeHeading').scrollIntoView({block:'start',behavior:'instant'})
}
function openTrip(t,base=mapHash(t),editorialOwner=t){
 mapPhotoChoice=null;
 $('showBoth').checked=true;
 trip=groupTrip(t);$('landing').hidden=true;$('detail').hidden=false;
 const intro=$('editorialTripIntro');
 if(intro){intro.textContent=typeof editorialIntro==='function'?editorialIntro(editorialOwner):'';intro.hidden=!intro.textContent}
 $('albumHighlights').innerHTML=tripHighlights(t);
 $('tripImage').src=heroSrc(t);$('tripName').textContent=t.title;$('tripName').style.fontSize=t.title.length>20?'clamp(2.35rem,5vw,4.8rem)':t.title.length>11?'clamp(2.8rem,6.8vw,7.8rem)':'';
 $('tripMeta').innerHTML=lead(t);
 const photos=t.media.filter(m=>!m.video).slice(0,3);
 $('albumShortcut').hidden=!photos.length;
 $('albumShortcut').innerHTML='<span class="stack">'+photos.map((m,i)=>`<img alt="" src="${esc(m.thumb||m.src)}" style="--n:${i}">`).join('')+'</span><span>'+icon('photos')+' View '+(t.media.some(m=>m.video)?'gallery':'photos')+'</span>';
 $('albumShortcut').onclick=()=>{filterPhotos=false;album();$('photoHeading').scrollIntoView({block:'start'})};
 $('tripStats').innerHTML=[[t.kind,routeCount(t)],['route',fmtMile(t,1)],['photos',mediaCount(t)]].map(([glyph,s])=>`<div class="stat">${icon(glyph)}${s}</div>`).join('');
 $('editLocal').hidden=!t.local;$('editLocal').onclick=()=>editTrip(t);
 const chapters=tripIndex();
 $('another').hidden=chapters.length===1;$('another').onclick=()=>explore(chapters[(chapterIndex(t)+1)%chapters.length]);
 const back=document.querySelector('.crumb');
 const collection=collectionFor(t);
 if(collection?.returns&&back&&!fromGallery(t)){
  back.textContent='← '+collection.title;
  back.href=visitsHash(collection)
 }else if(back){
  back.innerHTML=icon('prev')+(t.seasonal?' All seasons':' All adventures');
  const place='#places/'+encodeURIComponent(t.title),saved=history.state?.seasonMap;
  back.href=t.seasonal?($('destinations')?'':'index.html')+(saved?.startsWith(place+'?')?saved:place):galleryHash()
 }
 t.mapLink=base;
 t.routeLinks=routeLinks(t.routes,base);
 const index=t.routeLinks.indexOf(pageHash());
 if(index<0&&mapPath(pageHash())?.[2])replaceHash(base);
 choose(index)
}
function visitDate(t){
 if(t.placeOnly)return shortDate(t);
 const start=new Date(t.date+'T12:00:00'),end=new Date((t.lastDay||t.date)+'T12:00:00');
 if(!Number.isFinite(+start)||!Number.isFinite(+end))return shortDate(t);
 const fmt=new Intl.DateTimeFormat('en-US',{day:'numeric',month:'short',year:start.getFullYear()===end.getFullYear()?undefined:'numeric'});
 return fmt.formatRange&&end>=start?fmt.formatRange(start,end):fmt.format(start)
}
function visitTitle(t){
 const year=t.date?.slice(0,4);
 if(!/^\d{4}$/.test(year))return t.title;
 if(t.destination==='Tour de Palm Springs')return year+' Tour';
 return year+' · '+t.title
}
function showVisits(group){
 const panel=$('returnVisits');
 if(wide)setWide(false);
 for(const d of $all('dialog[open]'))d.close();
 trip=null;selected=-1;focusPhoto=-1;filterPhotos=false;
 current=chapterIndex(group);
 $('landing').hidden=$('detail').hidden=true;
 $('goMap').classList.remove('active');$('goTrips').classList.add('active');
 const cards=group.returns.map(t=>{
  const href=adventureHash(t.id);
  const s=t.summary;
  const photos=s?.photos??(t.albumPhotos||t.media).filter(m=>!m.video).length;
  const videos=s?.videos??(t.albumPhotos||t.media).filter(m=>m.video).length;
  const info=[t.region,!t.placeOnly&&human(s?.routes??t.tracksCount,'route'),photos&&human(photos,'photo'),videos&&human(videos,'video')].filter(Boolean).join(' · ');
  return `<a class="visitLink" href="${esc(href)}">
    <div class="visitArt"><img alt="" loading="lazy" src="${esc(heroSrc(t))}">${!t.cover&&!t.placeOnly?silhouette(groupTrip(t)):''}<span>${icon('next')}</span></div>
    <p>${esc(visitDate(t))}</p><h2>${esc(visitTitle(t))}</h2><span>${esc(info)}</span></a>`
 }).join('');
 panel.innerHTML=`<div class="tripHero"><img alt="" src="${esc(heroSrc(group))}"><div class="heroCopy">
  <a class="visitsBack" href="${fromGallery(group)?galleryHash():'#home'}">${icon('prev')} ${fromGallery(group)?'All adventures':'World map'}</a>
  <div><div class="smallcaps">${esc([group.region,returnInfo(group)].filter(Boolean).join(' · '))}</div><h1 tabindex="-1">${esc(group.title)}</h1></div>
  </div></div>${typeof editorialIntroBlock==='function'?editorialIntroBlock(group):''}<div class="visitGrid">${cards}</div>`;
 panel.hidden=false;
 document.title=group.title+' · Fratamico Adventures';
 window.scrollTo({top:0,behavior:'instant'});
 panel.querySelector('h1').focus({preventScroll:true})
}
function navigate(scroll=true){
 // Hiding a chapter does not stop audio from a playing embed.
 $all('.tripHighlights').forEach(section=>section.remove());
 if(history.state?.adventureGrid)gridOrigin=history.state.adventureGrid;
 if(!location.hash||location.hash==='#home')gridOrigin=null;
 $('placeMap').hidden=$('returnVisits').hidden=true;
 // Old links use recording IDs. Resolve those against the original feed,
 // even after the local library has taken over the gallery.
 const legacy=tripForHash(location.hash,publishedMaps?.source);
 if(legacy)replaceHash(legacy.placeOnly&&publishedMaps?'#adventure/'+publishedMaps.names.get(legacy.id):mapHash(legacy));
 if(location.hash.startsWith('#photos/')){
  const name=(publishedMaps||albumLinks()).names.get(location.hash.slice(8));
  if(name)replaceHash('#adventure/'+name)
 }
 const linked=photoPath(location.hash),hash=linked?.page||location.hash;
 if(globalThis.journalReview?.navigate(hash))return;
 const album=namedAlbum(hash);
 if(album&&hash!==adventureHash(album.id))replaceHash(adventureHash(album.id));
 if(album?.albumPhotos){
  showPhotoCollection(album);
  if(linked)openLinkedPhoto(album);
  return
 }
 if(album?.visits){location.replace('#places/'+encodeURIComponent(album.title));return}
 if(location.hash.startsWith('#visits/')){
  const group=returnGroups().find(t=>visitsHash(t)===location.hash||'#visits/'+encodeURIComponent(t.title)===location.hash);
  if(group){replaceHash(visitsHash(group));showVisits(group);return}
 }
 const map=mapPath(hash);
 const t=album||legacy||(map&&(publishedMaps?.maps.get(map[1])||albumLinks().maps.get(map[1])));
 for(const d of $all('dialog[open]'))d.close();
 const gallery=location.hash.match(/^#(?:adventures|trips)(?:\/(\d{4}))?$/);
 const year=gallery?.[1],atTrips=!!gallery;
 if(gallery)replaceHash('#adventures'+(year?'/'+year:''));
 $('goMap').classList.toggle('active',!t&&!atTrips);$('goTrips').classList.toggle('active',!!t||atTrips);
 if(wide)setWide(false);
 if(t?.placeOnly){showPlaceMap(t)}
 else if(t){openTrip(t)}
 else{const last=trip&&!globalThis.journalReview?chapterIndex(trip):current;trip=null;selected=-1;focusPhoto=-1;filterPhotos=false;$('landing').hidden=false;$('detail').hidden=true;feature(last<0?0:last)}
 document.title=t?t.title+' · Fratamico Adventures':'Fratamico Adventures • Our travel atlas';
 if(map&&t&&!t.placeOnly)scrollToRoutes();
 else if(scroll||atTrips){
  if(atTrips){
   const restored=(!year||galleryHash()===location.hash)&&restoreGrid();
   if(!restored&&!(year&&showGalleryYear(year)))$('trips').scrollIntoView({block:'start',behavior:'instant'})
  }
  else window.scrollTo({top:0,behavior:'instant'})
 }
 if(atTrips)gridOrigin=null;
 if(t&&linked)openLinkedPhoto(t)
}
if('scrollRestoration' in history)history.scrollRestoration='manual';
window.addEventListener('hashchange',e=>{
 if(!syncPhotoView(new URL(e.oldURL).hash)&&!syncRouteView())navigate()
});
window.addEventListener('resize',()=>{if(!$('placeMap').hidden)$('placeMap').drawMap?.();else if(trip)makeMap();else if(!$('landing').hidden){worldZoom=1;wx=wy=0;drawDots();worldPins()}});
/* OPTIONAL_LOCAL_JOURNAL */
cards();navigate(false);

