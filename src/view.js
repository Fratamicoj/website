
const clamp=(x,min=0,max=1)=>Math.max(min,Math.min(max,x));
const meters=1609.344,rad=Math.PI/180;
function distance(a,b){
 const h=Math.sin((b[0]-a[0])*rad/2)**2+Math.cos(a[0]*rad)*Math.cos(b[0]*rad)*Math.sin((b[1]-a[1])*rad/2)**2;
 return 12742000*Math.asin(Math.sqrt(Math.min(1,h)))
}
function measure(points){
 let d=0,up=0,down=0,secs=0,dist=[0];
 for(let i=1;i<points.length;i++){
   let p=points[i-1],q=points[i];
   if(p[4]===q[4]){
    d+=distance(p,q);
    if(q[2]!=null&&p[2]!=null){up+=Math.max(0,q[2]-p[2]);down+=Math.max(0,p[2]-q[2])}
    if(q[3]&&p[3])secs+=Math.max(0,(q[3]-p[3])/1000)
   }
   dist.push(d)
 }
 return {d,up,down,secs,dist:dist.map(v=>v/(d||1))}
}
function replayProjection(points){
 const mid=points[0][1],xy=points.map(p=>[((p[1]-mid+540)%360-180)*rad,-Math.log(Math.tan(Math.PI/4+clamp(p[0],-85,85)*rad/2))]);
 let l=Infinity,r=-Infinity,t=Infinity,b=-Infinity;
 xy.forEach(([x,y])=>{l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y)});
 const k=Math.min(435/(r-l||1e-10),247/(b-t||1e-10));
 const screen=([x,y])=>[250+(x-(r+l)/2)*k,155+(y-(b+t)/2)*k];
 const project=([lat,lon])=>screen([(lon-mid)*rad,-Math.asinh(Math.tan(clamp(lat,-85,85)*rad))]);
 const inverse=(x,y)=>[Math.atan(Math.sinh((155-y)/k-(b+t)/2))/rad,mid+((x-250)/k+(r+l)/2)/rad];
 return {xy:xy.map(screen),project,inverse}
}
function toXY(points){return replayProjection(points).xy}
function along(dist,at){
 let a=0,b=dist.length-1;while(a+1<b){let k=(a+b)>>1;if(dist[k]<=at)a=k;else b=k}
 return [a,b,clamp((at-dist[a])/(dist[b]-dist[a]||1))]
}
const line=(p,q,f)=>p+(q-p)*f;
function byDistance(values,dist,f){
 const [i,j,r]=along(dist,f);
 return values[i].map((v,k)=>line(v,values[j][k],r))
}
const fmtMile=(t,f)=>(t.miles*f).toFixed(1)+' mi';
const round=v=>Math.round(v*10)/10;
let halt=()=>{};
function viewer(t,autoplay=false){
 halt();
 const points=t.points,dist=t.dist||measure(points).dist,{xy,project,inverse}=replayProjection(points);
 const route=$('visit'),h=points.map(p=>p[2]).filter(Number.isFinite),lo=h.reduce((m,n)=>Math.min(m,n),Infinity),hi=h.reduce((m,n)=>Math.max(m,n),-Infinity);
 const all=[...(t.cover&&!t.media.some(m=>m.src===t.cover||m.poster===t.cover)?[{title:t.title,src:t.cover,at:0,cover:true}]:[]),...t.media.filter(m=>m.at!=null)].sort((a,b)=>a.at-b.at);
 let path='',profile='',last=-2;
 const stride=Math.ceil(points.length/4500);
 for(let i=0;i<points.length;i++){
   let p=points[i],fresh=i===0||points[i-1][4]!==p[4];
   if(i%stride&&!fresh&&points[i+1]?.[4]===p[4])continue;
   let [x,y]=xy[i];
   path+=(fresh?'M':'L')+round(x)+' '+round(y);
   const z=h.length&&p[2]!=null?(p[2]-lo)/(hi-lo||1):.15;
   if(i===points.length-1||dist[i]>last+.0009){profile+=(profile?'L':'M')+round(dist[i]*1000)+' '+round(63-z*56);last=dist[i]}
 }
 $('vTitle').textContent=t.title;$('vPlace').textContent=[t.region,shortDate(t)].filter(Boolean).join('  ·  ');$('vStats').innerHTML=makeStats(t);
 $('mapLabel').textContent=t.demo?'GPS route':'GPS track';
 $('total').textContent=fmtMile(t,1);$('localActions').hidden=$('exportWarn').hidden=!t.local;
 $('mapLabel').title='View this point in Google Maps';
 if(t.temporary)$('mapLabel').textContent='Session only. Save as HTML to keep.';
 $('editTrip').onclick=()=>{route.close();editTrip(t)};
 $('downloadTrip').onclick=()=>saveOffline(t);
 $('stage').hidden=!all.length;
 $('replayCredit').innerHTML=allowBasemaps?TrailMap.credits:'';
 const stops=all.map((m,i)=>{const [x,y]=byDistance(xy,dist,m.at);return `<g class="stop" data-i="${i}" tabindex="0" role="button" aria-label="${esc(m.title)}" transform="translate(${x} ${y})"><rect x="-13" y="-13" width="26" height="26" rx="5.8" fill="white" stroke="#285744" stroke-width="2.3"/><g transform="translate(-8,-8)"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#204739" stroke-linecap="round" stroke-linejoin="round" stroke-width="2">${glyph[m.video?'play':'camera']}</svg></g></g>`}).join('');
 $('plot').innerHTML=`<g class="geoBase" pointer-events="none"></g><g stroke-linejoin="round" stroke-linecap="round" fill="none"><path d="${path}" stroke="white" stroke-width="9"/><path d="${path}" stroke="#86a193" stroke-width="5"/><path id="travel" d="${path}" stroke="#164e39" stroke-width="5" pathLength="1" stroke-dasharray="0 1"/></g><g class="geoNames" pointer-events="none"></g>${stops}<g id="cursor" pointer-events="none"><circle r="16" fill="#ec9a22" opacity=".28"/><circle r="9" fill="#fcaf34" stroke="white" stroke-width="3"/></g>`;
 $('elev').innerHTML=`<defs><clipPath id="clip"><rect id="done" width="0" height="80"/></clipPath></defs><path d="${profile}L1000 68H0Z" fill="#e2e8df"/><path d="${profile}L1000 68H0Z" fill="#f4cd75" clip-path="url(#clip)"/><path d="${profile}" fill="none" stroke="#658676" stroke-width="1.6" vector-effect="non-scaling-stroke"/>${all.map(m=>`<path d="M${m.at*1000} 53v14" stroke="#1c493a" stroke-width="2" vector-effect="non-scaling-stroke"/>`).join('')}<path id="needle" d="M0 0V70" stroke="#ae651b" stroke-width="3" vector-effect="non-scaling-stroke"/>`;
 $('moments').innerHTML=all.map((m,i)=>`<button class="shot" aria-label="${esc(m.title)} at ${fmtMile(t,m.at)}">${m.video?`<video preload="metadata" muted playsinline src="${esc(m.src)}#t=0.1"></video>`:`<img loading="lazy" alt="" src="${esc(m.thumb||m.src)}">`}<span>${m.video?'▶ ':''}${m.cover?'Start':fmtMile(t,m.at)}</span></button>`).join('');
 const thumbs=$all('.shot');
 t.media.forEach((m,i)=>{
  if(m.at!=null)return;
  const g=document.createElement('button');g.className='shot';g.setAttribute('aria-label',m.title+' in gallery');
  g.innerHTML=(m.video?'<video muted playsinline preload="metadata" src="'+esc(m.src)+'"></video>':'<img loading="lazy" alt="" src="'+esc(m.thumb||m.src)+'">')+'<span>Gallery</span>';
  g.onclick=()=>{pause();photo(t,i)};$('moments').append(g)
 });let at=0,speed=1,request=0,playing=false,shown=-1,until=0,previous=0;
 function show(i){
  if(i===shown)return;
  shown=i;let m=all[i];
  $('bigger').hidden=!m;
  $('frame').innerHTML=!m?'<div style="color:#fff;padding:30px">No photos yet</div>':m.video?`<video src="${esc(m.src)}" controls playsinline preload="metadata"></video>`:`<img style="object-fit:${m.cover||t.demo?'cover':'contain'}" alt="${esc(m.title)}" src="${esc(m.src)}">`;
  $('desc').textContent=m?.title||'';$('desc').hidden=!!m?.video;
  const v=$('frame').querySelector('video');if(v){v.onplay=()=>pause();v.onended=()=>{if(at<1)play()}}
  $('bigger').onclick=()=>{pause();photo(t,m.cover?t.media.length:t.media.indexOf(m))};
  thumbs.forEach((s,j)=>s.setAttribute('aria-current',j===i));
  const s=thumbs[i],a=$('moments');if(s)a.scrollLeft=Math.max(0,s.offsetLeft-a.offsetLeft-a.clientWidth/2+50)
 }
 function move(f,select){
  at=clamp(f);
  const [x,y]=byDistance(xy,dist,at),[i,j,r]=along(dist,at);
  const z=points[i][2],p=points[i];
  $('cursor').setAttribute('transform',`translate(${x},${y})`);
  $('travel').setAttribute('stroke-dasharray',at+' 1');
  $('height').textContent=z==null?'':Math.round(line(z,points[j][2]??z,r)*3.28084).toLocaleString('en-US')+' ft elevation';
  $('mile').textContent=fmtMile(t,at);
  if(!t.temporary)$('mapLabel').innerHTML=`<a target="_blank" rel="noopener noreferrer" href="https://www.google.com/maps/search/?api=1&query=${p[0]},${p[1]}">${p[0].toFixed(4)}°, ${p[1].toFixed(4)}°</a>`;
  $('done').setAttribute('width',at*1000);$('needle').setAttribute('transform',`translate(${clamp(at*1000,1,999)} 0)`);
  $('seek').value=Math.round(at*10000);$('seek').setAttribute('aria-valuetext',fmtMile(t,at));
  show(select??Math.max(0,all.findLastIndex(m=>m.at<=at+.00001)))
 }
 function pause(){
  playing=false;cancelAnimationFrame(request);$('run').innerHTML=icon('play');$('run').setAttribute('aria-label',at===1?'Replay trip':'Play route')
 }
 function tick(now){
  if(!playing)return;
  const dt=Math.min(90,now-previous);previous=now;
  if(now>=until){
   let next=at+dt*speed/17500,m=all.find(m=>m.at>at&&m.at<=next);
   if(m){next=m.at;until=now+1350/speed}
   move(next);
   if(at>=1){pause();return}
  }
  request=requestAnimationFrame(tick)
 }
 function play(){
  if(playing)return;
  $('frame').querySelector('video')?.pause();
  if(at>=.999999)move(0);
  playing=true;previous=performance.now();until=0;$('run').innerHTML=icon('pause');$('run').setAttribute('aria-label','Pause route');request=requestAnimationFrame(tick)
 }
 function jump(i){pause();move(all[i].at,i)}
 $('run').onclick=()=>playing?pause():play();
 $('seek').oninput=e=>{pause();move(+e.target.value/10000)};
 $('seek').onpointerdown=pause;
 $('seek').onwheel=e=>{if(document.activeElement===$('seek')){e.preventDefault();pause();move(at+clamp(e.deltaY,-80,80)/1800)}};
 $('plot').onclick=e=>{
 if(e.target.closest('.stop'))return;
 const svg=$('plot'),pt=svg.createSVGPoint();pt.x=e.clientX;pt.y=e.clientY;
 const here=pt.matrixTransform(svg.getScreenCTM().inverse());
 let d=Infinity,k=0;xy.forEach(([x,y],i)=>{let v=(x-here.x)**2+(y-here.y)**2;if(v<d){d=v;k=i}});
 if(d<1300){pause();move(dist[k])}
 };
 $('speed').textContent='1×';$('speed').onclick=()=>{speed=speed===4?1:speed*2;$('speed').textContent=speed+'×'};
 thumbs.forEach((s,i)=>s.onclick=()=>jump(i));
 $all('#plot .stop').forEach((s,i)=>{s.onclick=()=>jump(i);s.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();jump(i)}}});
 route.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)&&e.target!==$('seek')&&e.target.tagName!=='VIDEO'&&all.length){e.preventDefault();jump(clamp(shown+(e.key==='ArrowLeft'?-1:1),0,all.length-1))}};
 halt=()=>{pause();$('frame').replaceChildren();$('moments').replaceChildren()};
 route.onclose=halt;
 route.showModal();
 if(allowBasemaps)TrailMap.update($('plot'),TrailMap.viewport(500,310,project,inverse),geo.mt,true);
 route.scrollTop=0;pause();move(0);if(autoplay)play()
}

