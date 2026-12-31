// Visible OpenFreeMap vector tiles only. The renderer shares the route projection
// so every pan, zoom and resize keeps GPS, photos and background features aligned.
const allowBasemaps=true;
const TrailMap=(()=>{
 const mountain=/* MOUNTAIN */{};
 const credits='<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap</a> · <a href="https://openfreemap.org/" target="_blank" rel="noopener">OpenFreeMap</a> · <a href="https://openmaptiles.org/" target="_blank" rel="noopener">© OpenMapTiles</a>';
 const controls='<div class="mapCredit"><span>'+credits+'</span><span class="mapActions"><button type="button" class="mapRetry" hidden>Retry</button><small class="mapState" aria-live="polite"></small><button type="button" class="baseToggle">Hide map</button></span></div>';
 const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';');
 const lat=y=>Math.atan(Math.sinh(Math.PI*(1-2*y)))*180/Math.PI;
 const merc=a=>(1-Math.asinh(Math.tan(Math.max(-85.05112878,Math.min(85.05112878,a))*Math.PI/180))/Math.PI)/2;
 const f=n=>Math.round(n*10)/10;
 // Determine visible tiles in the current north-up drawing.
 function viewport(w,h,project,inverse,dark=false){
  const [n,west]=inverse(0,0),[s,e]=inverse(w,h);
  const z=Math.max(0,Math.min(14,Math.ceil(Math.log2(360*w/((e-west)*512)))));
  const k=2**z,tiles=[];
  for(let j=Math.max(0,Math.floor(merc(n)*k));j<=Math.min(k-1,Math.floor(merc(s)*k));j++){
   for(let i=Math.floor((west+180)/360*k);i<=Math.floor((e+180)/360*k);i++){
    if(tiles.length>=32)break;
    const x=(i%k+k)%k;
    tiles.push({i,j,x,key:z+'/'+x+'/'+j});
   }
   if(tiles.length>=32)break
  }
  return {w,h,n,s,west,e,z,k,tiles,project,dark}
 }
 function colors(dark){
  return dark?{land:'#123536',green:'#1c4640',park:'#1a413a',water:'#194d64',road:'#597574',minor:'#3b5e5f',path:'#698c76',urban:'#254243',building:'#345452',edge:'#758c83',ink:'#e8efdc',halo:'#0a2b2d',lift:'#a3beb6',run:'#668c82'}:
   {land:'#f2f0e6',green:'#c4dbc2',park:'#d7e6ce',water:'#99cadc',road:'#fffefa',minor:'#fff',path:'#9d8b6e',urban:'#e8e6de',building:'#d5d4c9',edge:'#acaaa2',ink:'#344f48',halo:'#fffef4',lift:'#5a7976',run:'#9bbab0'}
 }
 function style(layer,c,type,p,z){
  switch(layer){
   case 'water':return ['water',0,4];
   case 'waterway':return ['water',c==='river'?2.4:1,5];
   case 'park':return ['park',0,0];
   case 'landcover':return [(['wood','forest'].includes(c)?'green':'park'),0,1];
   case 'landuse':return [(['residential','industrial','commercial','retail'].includes(c)?'urban':'park'),0,2];
   case 'building':return z>=14?['building',0,3]:null;
   case 'boundary':return p.admin_level<=4?['edge',1,6,'4 4']:null;
   case 'transportation':
    if(type!==2)return null;
    if(['path','track','service','pedestrian','steps','bridleway','cycleway'].includes(c))return ['path',1.2,7,'3 3'];
    if(['aerialway','rail','transit'].includes(c))return ['lift',1.4,7,'5 3'];
    if(['motorway','trunk','primary','secondary','tertiary'].includes(c))return ['road',z>10?3.3:1.65,9];
    return ['minor',1.45,8];
  }
 }
 function render(v,loaded,runs,uid){
  const {w,h,n,s,west,e,z,k,project,dark}=v,c=colors(dark);
  let base='',labels='',ski=false;
  const names=[],boxes=[],used=new Set();
  const path=points=>points.map(([x,y],i)=>(i?'L':'M')+f(x)+' '+f(y)).join('');
  const line=(d,color,px,dash,opacity=1)=>'<path d="'+d+'" '+(px?'fill="none" stroke="'+color+'" stroke-width="'+px+'"':'fill="'+color+'" fill-rule="evenodd"')+(dash?' stroke-dasharray="'+dash+'"':'')+' opacity="'+opacity+'"/>';
  for(const tile of v.tiles){
   const features=loaded.get(tile.key);if(!features)continue;
   const {i,j}=tile,group=new Map();
   const at=(a,b)=>project([lat((j+b)/k),360*(i+a)/k-180]);
   const [x0,y0]=at(0,0),[x1,y1]=at(1,1);
   const id='tile'+uid+'_'+i+'_'+j;
   for(const {layer,props:p,lines,extent,type} of features){
    const cls=p.class;
    const xy=([a,b])=>at(a/extent,b/extent);
    const name=p['name:en']||p.name_en||p.name;
    if(name&&['place','mountain_peak','water_name','transportation_name'].includes(layer)){
     const road=layer==='transportation_name';
     if(road&&z<13)continue;
     const pts=lines[0];if(!pts.length)continue;
     const pt=pts[Math.floor(pts.length/2)];
     const city=cls==='city'||cls==='town';
     names.push({name,point:xy(pt),size:city?15:road?11:12,priority:city?4:road?12:layer==='place'?6:8});
     continue
    }
    const paint=style(layer,cls,type,p,z);if(!paint)continue;
    const key=paint.join('|');
    if(!group.has(key))group.set(key,{paint,parts:[]});
    const parts=group.get(key).parts;
    for(const pts of lines)parts.push(path(pts.map(xy))+(type===3?'Z':''))
   }
   const clip='<rect x="'+f(x0)+'" y="'+f(y0)+'" width="'+f(x1-x0+.3)+'" height="'+f(y1-y0+.3)+'"/>';
   base+='<clipPath id="'+id+'">'+clip+'</clipPath><g clip-path="url(#'+id+')"><g fill="'+c.land+'">'+clip+'</g>';
   for(const {paint:[color,width,,dash],parts} of [...group.values()].sort((a,b)=>a.paint[2]-b.paint[2])){
    const d=parts.join('');
    if(width>=3)base+=line(d,c.edge,width+1.45,null,.65);
    base+=line(d,c[color],width,dash)
   }
   base+='</g>'
  }
  // The OSM resort extract stays available offline and at every zoom.
  if(n>=37.622&&s<=37.66&&west<=-118.98&&e>=-119.061&&z>=10){
   ski=true;
   base+=line(runs.map(([,pts])=>path(pts.map(project))).join(''),c.run,1.25,null,.7);
   for(const [name,pts] of mountain.lifts){
    const xy=pts.map(project);
    base+=line(path(xy),c.lift,1.4,'4 2',.9);
    for(const [x,y] of [xy[0],xy.at(-1)])base+='<circle cx="'+f(x)+'" cy="'+f(y)+'" r="2.1" fill="'+c.lift+'"/>';
    if(z>=14)names.push({name,point:xy[Math.floor(xy.length/2)],size:12,priority:3})
   }
   for(const [title,a,b] of mountain.places){
    const major=title.includes('Lodge')||title.includes('summit');
    names.push({name:title.replace('Eleven53 (summit)','Mammoth Summit'),point:project([a,b]),size:major?14:12,priority:major?0:2,mark:true})
   }
   if(w/(e-west)>18000)for(const [name,pts] of runs){
    if(name&&pts.length>=5)names.push({name,point:project(pts[Math.floor(pts.length/2)]),size:11,priority:10})
   }
  }
  for(const {name,point:[a,b],size,mark} of names.sort((a,b)=>a.priority-b.priority)){
   if(used.has(name)||name.length>40||a<2||b<2||a>w-2||b>h-2)continue;
   const half=name.length*size*.287+5;
   if(half>w/2-6)continue;
   const x=f(Math.min(w-half-5,Math.max(half+5,a))),y=f(b-(mark?14:0));
   if(y<16||y>h-27||(y<54&&(x+half>w-47||x-half<50))||(dark&&y>h-62&&x+half>w-160))continue;
   if(boxes.some(([u,v,r])=>Math.abs(u-x)<r+half+5&&Math.abs(v-y)<21))continue;
   boxes.push([x,y,half]);used.add(name);
   if(mark)labels+='<circle cx="'+f(a)+'" cy="'+f(b)+'" r="3.7" stroke="'+c.halo+'" stroke-width="1.7" fill="'+c.ink+'"/>';
   labels+='<text x="'+x+'" y="'+y+'" dy=".32em" text-anchor="middle" fill="'+c.ink+'" stroke="'+c.halo+'" stroke-width="3.8" paint-order="stroke" stroke-linejoin="round" font-size="'+size+'" font-weight="'+(mark?700:550)+'">'+esc(name)+'</text>'
  }
  return {base,labels,ski}
 }
 const cache=new Map(),pending=new Map(),queue=[],states=new WeakMap();
 let active=0,serial=0;
 async function load(url){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),9000);
  try{
   const res=await fetch(url,{credentials:'omit',signal:controller.signal});
   if(!res.ok)throw Error('Map unavailable');
   let bytes=new Uint8Array(await res.arrayBuffer());
   if(bytes[0]===31&&bytes[1]===139){
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    bytes=new Uint8Array(await new Response(stream).arrayBuffer())
   }
   return vectorTile(bytes)
  }finally{clearTimeout(timer)}
 }
 async function readTile(tile){
  const result=await load('https://tiles.openfreemap.org/planet/latest/'+tile.key+'.pbf');
  cache.set(tile.key,result);
  if(cache.size>48)cache.delete(cache.keys().next().value);
  return result
 }
 function pump(){
  while(active<4&&queue.length){
   const {tile,done,needed}=queue.shift();
   if(!needed.some(fn=>fn())){pending.delete(tile.key);done(false);continue}
   active++;
   readTile(tile).then(()=>done(true),()=>done(false)).finally(()=>{active--;pending.delete(tile.key);pump()})
  }
 }
 function request(tile,check){
  if(cache.has(tile.key))return Promise.resolve(true);
  if(pending.has(tile.key)){
   const job=pending.get(tile.key);job.needed.push(check);return job.promise
  }
  const job={tile,needed:[check]};
  job.promise=new Promise(resolve=>{job.done=resolve});
  pending.set(tile.key,job);queue.push(job);pump();return job.promise
 }
 function update(host,v,runs,preview=false){
  if(!host)return;
  const under=host.querySelector('.geoBase'),over=host.querySelector('.geoNames');
  const toggle=host.querySelector('.baseToggle'),status=host.querySelector('.mapState'),retry=host.querySelector('.mapRetry');
  if(!under||!over||(!preview&&(!toggle||!status||!retry)))return;
  let state=states.get(host);
  if(!state){state={uid:++serial,enabled:true};states.set(host,state)}
  clearTimeout(state.timer);state.observer?.disconnect();
  state.view=v;
  const current=()=>state.view===v&&state.enabled&&host.isConnected!==false;
  if(!preview){
   toggle.onclick=()=>{state.enabled=!state.enabled;update(host,v,runs)};
   toggle.textContent=state.enabled?'Hide map':'Show map';
   retry.onclick=()=>update(host,v,runs);
   retry.hidden=true;status.textContent='';
  }
  if(!state.enabled){under.innerHTML=over.innerHTML='';return}
  const paint=()=>{
   const drawing=render(v,cache,runs,state.uid);
   under.innerHTML=drawing.base;over.innerHTML=drawing.labels;
   return drawing.ski
  };
  if(!preview)paint();
  if(typeof window.fetch!=='function')return;
  const start=()=>{state.timer=setTimeout(async()=>{
   if(!current())return;
   if(preview)paint();else status.textContent='Loading map…';
   const fetched=await Promise.all(v.tiles.map(tile=>request(tile,current)));
   if(!current())return;
   const ski=paint(),ok=fetched.every(Boolean);
   if(preview)return;
   retry.hidden=ok;
   status.textContent=ok?'':fetched.some(Boolean)?'Partial map':ski?'Offline ski map':'Routes only'
  },180)};
  if(typeof IntersectionObserver==='undefined'){start();return}
  const observer=state.observer=new IntersectionObserver(entries=>{
   if(current()&&entries.some(e=>e.isIntersecting)){observer.disconnect();start()}
  });
  state.observer.observe(host)
 }
 // A trip card reuses the same projected map, without navigation controls.
 function preview(host,paths,runs,dark=false){
  if(!host||!paths.length)return;
  const w=520,h=dark?390:260;
  let west=Infinity,east=-Infinity,south=90,north=-90;
  for(const pts of paths)for(const [a,b] of pts){
   west=Math.min(west,b);east=Math.max(east,b);
   south=Math.min(south,a);north=Math.max(north,a)
  }
  const a=(north+south)/2,b=(east+west)/2,cos=Math.max(.03,Math.cos(a*Math.PI/180));
  const scale=Math.min((w-110)/Math.max(.001,(east-west)*cos),(dark?175:h-62)/Math.max(.001,north-south));
  const cy=dark?h*.41:h/2;
  const project=([lat,lon])=>[w/2+(lon-b)*scale*cos,cy+(a-lat)*scale];
  const inverse=(x,y)=>[a+(cy-y)/scale,b+(x-w/2)/(scale*cos)];
  const colors=dark?['#ffc47b','#91e2d5','#f78665']:['#ad4424','#006e67','#534299'];
  const lines=paths.map((pts,i)=>{
   const step=Math.ceil(pts.length/190);
   let d='';
   for(let j=0;j<pts.length;j++){
    if(j%step&&j!==pts.length-1)continue;
    const [x,y]=project(pts[j]);d+=(j?'L':'M')+f(x)+' '+f(y)
   }
   return '<path d="'+d+'" stroke="'+colors[i%colors.length]+'"/>'
  }).join('');
  host.innerHTML='<svg class="previewMap" viewBox="0 0 '+w+' '+h+'" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><g class="geoBase"></g><g fill="none" stroke-width="3.3" stroke-linejoin="round" stroke-linecap="round">'+lines+'</g><g class="geoNames"></g></svg>';
  update(host,viewport(w,h,project,inverse,dark),runs,true)
 }
 return {controls,credits,viewport,render,update,request,preview}
})();
