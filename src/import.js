
/*
TRIP FEED
To load trips automatically, have your script write trips.json alongside this
file on the web server. Reloading the page picks up changes. For file:// use
the JSON in the tripFeed element above or choose a trip JSON in Add trip.
No API credentials belong in this HTML. Download photos next to the site
and use relative paths in the feed. Only include tracks and media you want
visitors to see. Remove sensitive sections and strip EXIF before publishing.
A non-empty feed replaces all demos. Use a stable id for each grouped trip.

[
  {"id":"corsica-2026","title":"Corsica","kind":"Cycling","region":"Piana, France",
   "date":"2026-06-08","cover":"photos/bay.jpg",
   "routeNames":["Piana to the coast"],"tracks":[[[42.23,8.64,352,"2026-06-08T08:00:00Z"],
              [42.231,8.641,371,"2026-06-08T08:03:20Z"]]],
   "media":[{"src":"photos/bay.jpg","title":"The bay","lat":42.23,"lon":8.64},
            {"src":"photos/descent.mp4","video":true,"title":"Rolling","time":"2026-06-08T08:02:00Z"}]}
]
Each track is an array of [latitude, longitude, meters above sea level, ISO UTC
or epoch milliseconds]. Missing elevation or time may be null. Use one track
per leg in chronological order. Supply a matching routeNames array. Kind is Hiking, Cycling, or Skiing. A media
object can supply at (0 to 1 along total distance), lat and lon, and/or time.
An unmatched photo is kept in the gallery without a fabricated map location.
*/
const stamp=x=>typeof x==='number'&&isFinite(x)?x:Date.parse(x)||null;
const real=x=>x!==null&&x!==undefined&&x!==''&&Number.isFinite(+x);
const valid=p=>Array.isArray(p)&&real(p[0])&&real(p[1])&&Math.abs(p[0])<=90&&Math.abs(p[1])<=180;
const describe=kind=>/ski|snowboard/i.test(kind)?'Skiing':/rid|bik|cycl/i.test(kind)?'Cycling':'Hiking';
function normalize(tracks){
 return tracks.flatMap((leg,i)=>leg.filter(valid).map(p=>[+p[0],+p[1],real(p[2])?+p[2]:null,stamp(p[3]),i]))
}
function matchRouteMedia(m,points,dist){
 if(real(m.at)&&+m.at>=0&&+m.at<=1)return {at:+m.at,how:m.how||'Pinned'};
 const gps=valid([m.lat,m.lon]),time=stamp(m.time);
 if(!gps&&!time)return {at:null,how:'Unpinned'};
 let best=Infinity,at=null,how='Unpinned',alternatives=[],byTime=null,delta=Infinity;
 const mx=111195*Math.cos(+m.lat*rad);
 for(let j=1;j<points.length;j++){
  let a=points[j-1],b=points[j];if(a[4]!==b[4])continue;
  let timed=time&&a[3]&&b[3]&&b[3]>a[3];
  if(timed){
   const r=clamp((time-a[3])/(b[3]-a[3])),dt=Math.abs(time-line(a[3],b[3],r));
   if(dt<delta&&dt<=120000&&b[3]-a[3]<=900000){byTime=line(dist[j-1],dist[j],r);delta=dt}
  }
  if(!gps)continue;
  const x=((a[1]-m.lon+540)%360-180)*mx,y=(a[0]-m.lat)*111195,dx=((b[1]-a[1]+540)%360-180)*mx,dy=(b[0]-a[0])*111195;
  const r=clamp(-(x*dx+y*dy)/(dx*dx+dy*dy||1)),d=Math.hypot(x+dx*r,y+dy*r);
  if(d>180)continue;
  const dt=timed?Math.abs(time-line(a[3],b[3],r))/1000:Infinity;
  const score=d+(timed?Math.min(100,dt*.34):0);
  const f=line(dist[j-1],dist[j],r);
  alternatives.push([f,score]);
  if(score<best){best=score;at=f;how=dt<180?'GPS + time':'GPS'}
 }
 if(at===null&&!gps&&byTime!==null)return {at:byTime,how:'Time'};
 if(at!==null&&alternatives.some(([f,s])=>s<best+20&&Math.abs(f-at)>.06))return {at:null,how:'Multiple passes'};
 if(at===null&&gps)how='Off route';
 return {at,how}
}
function buildTrip(values,points,items){
 const stats=measure(points);if(!stats.d)throw Error('Choose a route with at least two different GPS points.');
 const kind=values.kind==='Mixed'?'Mixed':describe(values.kind);
 // When the source route is known, another day's closer pass cannot win.
 const legs=new Map();
 function locate(m){
  // Preserve a reviewed ambiguous pin after removing private timestamps.
  if(m.at==null&&['Multiple passes','Off route','Unpinned'].includes(m.how))return {at:null,how:m.how};
  if(m.at!=null||m.routeIndex==null)return matchRouteMedia(m,points,stats.dist);
  if(!legs.has(m.routeIndex)){
   const start=points.findIndex(p=>p[4]===m.routeIndex);
   if(start<0)return {at:null,how:'Unpinned'};
   let end=start+1;
   while(end<points.length&&points[end][4]===m.routeIndex)end++;
   const segment=points.slice(start,end);
   legs.set(m.routeIndex,{segment,dist:measure(segment).dist,start,end})
  }
  const {segment,dist,start,end}=legs.get(m.routeIndex);
  const found=matchRouteMedia({...m,at:m.routeAt},segment,dist);
  if(found.at!=null)found.at=line(stats.dist[start],stats.dist[end-1],found.at);
  return found
 }
 let media=items.map(m=>({...m,...locate(m)})).sort((a,b)=>(a.at??2)-(b.at??2));
 const secs=stats.secs,min=Math.round(secs/60);
 return {...values,kind,points,dist:stats.dist,media,cover:values.cover||media.find(m=>!m.video)?.src||'',miles:stats.d/meters,
 gain:points.some(p=>p[2]!=null)?Math.round((kind==='Skiing'?stats.down:stats.up)*3.28084):null,duration:secs?Math.floor(min/60)+'h '+min%60+'m':''}
}
function safeSource(v){
 if(typeof v!=='string'||!v)return '';
 if(/^https:\/\/d1sv1htalr3poi\.cloudfront\.net\/photos\/v1\/[a-f0-9]{64}\.(?:jpg|mp4)$/.test(v))return v;
 if(/^data:(?:image\/(?:jpeg|png|avif|webp|gif|heic|heif)|video\/(?:mp4|webm|quicktime));base64,/i.test(v))return v;
 if(/^[a-zA-Z0-9_\-.%/ ]+$/u.test(v)&&!v.startsWith('/')&&!v.includes('..'))return v;
 return ''
}
function photoText(m,i){
 const caption=String(m.caption||''),activityTitle=String(m.activityTitle||'');
 return {caption,activityTitle,title:caption||String(m.title||activityTitle||'Photo '+(i+1))}
}
function fromFeed(raw){
 const media=(raw.media||[]).map((m,i)=>({...photoText(m,i),thumb:safeSource(m.thumb),poster:safeSource(m.poster),src:safeSource(m.src),routeIndex:Number.isInteger(m.routeIndex)?m.routeIndex:undefined,lat:m.lat,lon:m.lon,time:m.time,at:m.at,routeAt:m.routeAt,how:m.how,video:!!m.video||/\.(mp4|mov|webm)$/i.test(m.src)})).filter(m=>m.src);
 const pts=normalize(raw.tracks||[raw.points||[]]);
 return buildTrip({id:String(raw.id||raw.title),title:String(raw.title||'Our trip'),date:String(raw.date||''),region:String(raw.region||''),lastDay:String(raw.lastDay||''),seasonal:!!raw.seasonal,season:String(raw.season||""),destination:String(raw.destination||'').trim(),tracksCount:raw.tracks?.length||1,kind:raw.kind,routeKinds:Array.isArray(raw.routeKinds)?raw.routeKinds:[],names:Array.isArray(raw.routeNames)?raw.routeNames.map(String):[],cover:safeSource(raw.cover)},pts,media)
}
async function readTracks(file){
 let xml;
 if(/\.gz$/i.test(file.name))xml=await new Response(file.stream().pipeThrough(new DecompressionStream('gzip'))).text();
 else xml=await file.text();
 const doc=new DOMParser().parseFromString(xml,'application/xml');
 const nodes=(o,s)=>Array.from(o.getElementsByTagNameNS('*',s));
 const value=(o,tag)=>nodes(o,tag)[0]?.textContent.trim();
 let segments=nodes(doc,'trkseg').map(s=>nodes(s,'trkpt'));
 if(!segments.length)segments=[nodes(doc,'rtept')];
 const tcx=nodes(doc,'Track');if(tcx.length)segments=tcx.map(s=>nodes(s,'Trackpoint'));
 let tracks=segments.map(leg=>leg.map(p=>[p.getAttribute('lat')??value(p,'LatitudeDegrees'),p.getAttribute('lon')??value(p,'LongitudeDegrees'),value(p,'ele')??value(p,'AltitudeMeters'),value(p,'time')??value(p,'Time')]).filter(valid)).filter(a=>a.length>1);
 if(!tracks.length)throw Error('No GPS track found in '+file.name);
 const parents=tcx.length?tcx:nodes(doc,'trkseg');
 const labels=parents.map(s=>value(s.parentNode||s,'name')||'');
 return {tracks,labels,title:value(doc,'name')||file.name.replace(/\.(gpx|tcx)(\.gz)?$/i,''),kind:describe(value(doc,'type')||nodes(doc,'Activity')[0]?.getAttribute('Sport')||file.name)}
}
function exif(view,start){
 const le=view.getUint16(start)===0x4949,u16=i=>view.getUint16(start+i,le),u32=i=>view.getUint32(start+i,le);
 if(u16(2)!==42)return {};
 function directory(pos){
  const tags={};if(!pos)return tags;
  const n=Math.min(512,u16(pos));
  for(let i=0;i<n;i++){
    let p=pos+2+12*i,id=u16(p),type=u16(p+2),count=u32(p+4);
    let size=({1:1,2:1,3:2,4:4,5:8})[type];
    if(!size||count>2048)continue;
    let at=count*size>4?u32(p+8):p+8;if(start+at+size*count>view.byteLength)continue;
    if(type===2)tags[id]=new TextDecoder().decode(new Uint8Array(view.buffer,view.byteOffset+start+at,count)).replace(/\0.*$/,'').trim();
    if(type===4)tags[id]=u32(at);
    if(type===5)tags[id]=Array.from({length:count},(_,k)=>u32(at+k*8)/u32(at+k*8+4))
  }
  return tags
 }
 const root=directory(u32(4)),tags=directory(root[34665]),gps=directory(root[34853]);
 const result={};
 const deg=([d,m,s],ref)=>(d+m/60+s/3600)*(/[SW]/.test(ref)?-1:1);
 if(gps[2]?.length>=3&&gps[4]?.length>=3){result.lat=deg(gps[2],gps[1]);result.lon=deg(gps[4],gps[3])}
 if(gps[29]&&gps[7]?.length>=3){
  const [h,m,s]=gps[7];result.time=stamp(gps[29].replaceAll(':','-')+'T00:00:00Z')+(h*3600+m*60+s)*1000
 }
 let date=tags[36867]||root[306];
 if(!result.time&&date)result.time=stamp(date.slice(0,10).replaceAll(':','-')+'T'+date.slice(11,19)+(tags[36881]||''));
 return result
}
function metadata(buffer,video){
 let view=new DataView(buffer),arr=new Uint8Array(buffer),m={};
 if(video){
  let str=new TextDecoder('latin1').decode(arr);
  const gps=str.match(/([+-]\d{2}\.\d+)([+-]\d{3}\.\d+)(?:[+-]\d+(?:\.\d+)?)?\//);
  if(gps){m.lat=+gps[1];m.lon=+gps[2]}
  const p=str.indexOf('mvhd');
  if(p>=0&&p+16<view.byteLength){let stamp=view.getUint8(p+4)===1?Number(view.getBigUint64(p+8)):view.getUint32(p+8);
   if(stamp>2082844800)m.time=(stamp-2082844800)*1000}
  return m
 }
 for(let i=0;i<arr.length-12;i++)if((arr[i]===73&&arr[i+1]===73&&arr[i+2]===42&&arr[i+3]===0)||(arr[i]===77&&arr[i+1]===77&&arr[i+2]===0&&arr[i+3]===42)){
  try{const data=exif(view,i);if(data.time||data.lat!=null)return data}catch{}
 }
 return m
}
async function readMedia(file){
 const video=file.type.startsWith('video/')||/\.(mp4|mov|m4v|webm)$/i.test(file.name);
 let meta={};
 try{
  meta=metadata(await file.slice(0,2048*1024).arrayBuffer(),video);
  if(video&&file.size>2048*1024){const tail=metadata(await file.slice(-2048*1024).arrayBuffer(),true);meta={...meta,...tail}}
 }catch{}
 return {file,src:URL.createObjectURL(file),video,...meta,title:file.name.replace(/\.[^.]+$/,'').replaceAll('_',' ')}
}

