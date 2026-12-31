
let db;
function storeRecord(action,item){
 return new Promise((resolve,reject)=>{
  if(!db){reject(Error('Local storage is unavailable.'));return}
  const tx=db.transaction('trips',action==='getAll'?'readonly':'readwrite'),s=tx.objectStore('trips');
  let req=action==='getAll'?s.getAll():action==='delete'?s.delete(item):s.put(item);
  tx.oncomplete=()=>resolve(req.result);tx.onabort=tx.onerror=()=>reject(tx.error)
 })
}
async function start(){
 let feed=[];
 try{
  let raw=JSON.parse($('tripFeed').textContent||'[]');
  if(!raw.length&&/^https?:$/.test(location.protocol)){
   const response=await fetch('trips.json',{cache:'no-store'});
   if(response.ok&&response.headers.get('content-type')?.includes('json'))raw=await response.json()
  }
  for(const trip of (Array.isArray(raw)?raw:[raw]))try{feed.push(fromFeed(trip))}catch(e){console.warn('Skipped trip',e.message)}
 }catch(e){console.warn('Using built-in trips',e.message)}
 let local=[];
 try{
  db=await new Promise((resolve,reject)=>{
   const req=indexedDB.open('the-long-way-v1',1);
   req.onupgradeneeded=()=>req.result.createObjectStore('trips',{keyPath:'id'});
   req.onsuccess=()=>resolve(req.result);req.onerror=()=>reject(req.error)
  });
  const records=await storeRecord('getAll');
  for(const record of records){
   const pics=record.media.map(m=>({...m,src:m.file?URL.createObjectURL(m.file):m.src}));
   local.push(buildTrip(record,record.points,pics))
  }
 }catch{}
 if(feed.length||local.length){
  if(feed.length){$('demo').hidden=$('aboutDemo').hidden=true;$('add').hidden=true}
  data=feed.length?feed:[...local,...samples];
  data.sort((a,b)=>b.date.localeCompare(a.date));
  feature(0);cards();navigate(false)
 }
}
let draft,editingId,busy=false,editor=$('creator');
function editTrip(t){
 editingId=t?.id;
 draft={legs:[],names:t?.names?.slice()||[],media:t?t.media.map(p=>({...p,routeIndex:undefined})):[],points:t?.points||[],cover:t?.fixedCover||'',source:t};
 if(t){let prev=-1;for(const p of t.points){if(p[4]!==prev){const part=[];part.label=t.names?.[draft.legs.length];draft.legs.push(part)}draft.legs.at(-1).push(p);prev=p[4]}}
 $('builder').reset();$('makeTitle').textContent=t?'Edit trip':'Add a trip';
 $('name').value=t?.title||'';$('kind').value=t?.kind||'Hiking';$('where').value=t?.region||'';$('when').value=t?.date||'';
 $('removeTrip').hidden=!t;$('removeTrip').textContent='Remove trip';$('review').hidden=!t;$('report').textContent='';$('placements').replaceChildren();
 if(t)updateReview();editor.showModal();editor.scrollTop=0
}
$('add').onclick=()=>editTrip();
function updateReview(){
 let points=draft.points=normalize(draft.legs);
 const metrics=measure(points);
 draft.miles=metrics.d/meters;
 $('review').hidden=!metrics.d;
 if(!metrics.d){$('report').textContent=draft.media.length?draft.media.length+' media files ready. Add a GPX or TCX track to place them.':'Choose a valid GPS track to continue.';return}
 const media=draft.media;
 for(const m of media){
  if(!m.manual&&!m.fixed)Object.assign(m,matchMedia({...m,at:null},points,metrics.dist))
 }
 const pending=media.filter(m=>m.at==null).length;
 $('report').textContent=draft.legs.length+' route segment'+(draft.legs.length===1?'':'s')+' · '+draft.miles.toFixed(1)+' mi · '+media.length+' media files'+(pending?'\n'+pending+' need review. Drag to place them or keep them in the gallery only.':'');
 $('placements').replaceChildren();
 if(media.length){let p=document.createElement('p');p.textContent='Check photo and video locations';p.style='font-weight:600;margin:15px 0';$('placements').append(p)}
 media.forEach((m,i)=>{
   const box=document.createElement('div');box.className='placement';
   box.innerHTML=(m.video?`<video controls playsinline preload="metadata" src="${esc(m.src)}"></video>`:`<img loading="lazy" alt="Trip photo" src="${esc(m.src)}">`)+`<div><div class="row"><span></span><button type="button">Remove</button></div><input type="text" maxlength="160" value="${esc(m.title)}" aria-label="Caption ${i+1}"><input type="range" min="0" max="10000" value="${m.at==null?0:Math.round(m.at*10000)}" aria-label="Mile marker ${i+1}"></div>`;
   const [caption,slider]=box.querySelectorAll('input'),label=box.querySelector('span');
   label.textContent=m.at==null?m.how+' · Gallery only':fmtMile(draft,m.at)+' · '+m.how;
   caption.oninput=()=>m.title=caption.value;
   slider.oninput=slider.onchange=()=>{m.manual=true;m.at=+slider.value/10000;m.how='Manual';label.textContent=fmtMile(draft,m.at)+' · Manual';$('report').textContent=draft.miles.toFixed(1)+' mi · '+media.filter(m=>m.at!=null).length+' pinned · '+media.filter(m=>m.at==null).length+' in gallery only'};
   box.querySelector('button').onclick=()=>{media.splice(i,1);updateReview()};
   $('placements').append(box)
 })
}
async function addFiles(files){
 if(busy||!files.length)return;
 busy=true;$('files').disabled=$('saveTrip').disabled=true;$('report').textContent='Reading files…';
 const errs=[];
 const session=draft;
 for(const file of files){
  if(session!==draft)break;
  try{
   if(/\.json$/i.test(file.name)){
    let value=JSON.parse(await file.text());
    if(Array.isArray(value)&&value.length!==1)throw Error('Choose one trip JSON at a time. Use trips.json on a server for the full collection.');
    const raw=Array.isArray(value)?value[0]:value,t=fromFeed(raw);
    if(!session.legs.length){$('name').value=t.title;$('where').value=t.region;$('kind').value=t.kind;$('when').value=t.date;session.cover=t.cover}
    session.names.push(...(t.names||[]));session.legs.push(...(raw.tracks||[raw.points]));session.media.push(...t.media.map(m=>({...m,fixed:m.at!=null})))
   }else if(/\.(gpx|tcx)(\.gz)?$/i.test(file.name)){
    const info=await readTracks(file);
    if(!session.legs.length){if(!$('name').value)$('name').value=info.title;$('kind').value=info.kind}
    for(let [i,leg] of info.tracks.entries()) {leg.label=info.labels?.[i]||info.title+(info.tracks.length>1?' '+(i+1):'');session.legs.push(leg)}
   }else if(/^(image|video)\//.test(file.type)||/\.(jpg|jpeg|heic|webp|png|mp4|webm|mov)$/i.test(file.name)){
    session.media.push(await readMedia(file))
   }else errs.push('Unsupported file: '+file.name)
  }catch(e){errs.push(e.message)}
 }
 busy=false;$('files').disabled=$('saveTrip').disabled=false;
 if(session!==draft)return;
 session.legs.sort((a,b)=>(stamp(a[0][3])||0)-(stamp(b[0][3])||0));
 session.names=session.legs.map((leg,i)=>leg.label||session.names[i]||('Route '+(i+1)));
 const start=stamp(session.legs[0]?.[0]?.[3]);
 if(start&&!$('when').value)$('when').value=new Date(start).toISOString().slice(0,10);
 updateReview();
 if(errs.length)$('report').textContent+='\n'+errs.join('\n');
 $('files').value=''
}
$('files').onchange=e=>addFiles([...e.target.files]);
const drop=$('dropzone');
drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};
drop.ondragleave=()=>drop.classList.remove('over');
drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');addFiles([...e.dataTransfer.files])};
$('builder').onsubmit=async e=>{
 e.preventDefault();if(busy||!draft.points.length)return;
 let values={local:true,names:draft.names,id:editingId||'local-'+Date.now(),title:$('name').value.trim()||'Our trip',date:$('when').value,region:$('where').value.trim(),kind:$('kind').value,cover:draft.cover,fixedCover:draft.cover};
 const record={...values,points:draft.points,media:draft.media.map(m=>({...m,src:m.file?'':m.src}))};
 let trip=buildTrip(values,draft.points,draft.media);
 $('saveTrip').disabled=true;
 try{await storeRecord('put',record)}catch{trip.temporary=true}
 $('saveTrip').disabled=false;
 data=[trip,...data.filter(t=>t.id!==trip.id)];activeFilter='All trips';cards();feature(0);editor.close();if(location.hash==="#trip/"+encodeURIComponent(trip.id))navigate();else go(trip);

};
$('removeTrip').onclick=async()=>{
 if($('removeTrip').textContent!=='Confirm removal'){$('removeTrip').textContent='Confirm removal';return}
 try{await storeRecord('delete',editingId)}catch{if(!draft.source?.temporary){$('report').textContent='Removal failed. Please try again.';return}}
 data=data.filter(t=>t.id!==editingId);if(!data.length)data=samples.slice();activeFilter='All trips';feature(0);cards();editor.close();location.hash='trips'
};
function dataURL(file){
 return new Promise((resolve,reject)=>{const r=new FileReader();r.onload=()=>resolve(r.result);r.onerror=()=>reject(r.error);r.readAsDataURL(file)})
}
async function saveOffline(t){
 const b=$('visit').open?$('downloadTrip'):$('downloadHere'); b.disabled=true;b.textContent='Preparing…';
 try{
  const media=[];
  for(const m of t.media){
   if(!m.file&&!m.src.startsWith('data:'))throw Error('This trip uses linked files. To save offline, add the original photos and videos.');
   media.push({src:m.file?await dataURL(m.file):m.src,title:m.title,video:m.video,at:m.at})
  }
  const tracks=[];let prev=-1;
  for(const p of t.points){if(prev!==p[4])tracks.push([]);tracks.at(-1).push(p.slice(0,4));prev=p[4]}
  let payload=JSON.stringify([{id:t.id,title:t.title,kind:t.kind,region:t.region,date:t.date,routeNames:t.names,tracks,media}]).replaceAll('<','\\u003c');
  const html=pristine.replace('<script id="tripFeed" type="application/json">[]<\/script>',()=>'<script id="tripFeed" type="application/json">'+payload+'<\/script>');
  if(html===pristine)throw Error('Cannot prepare this browser copy.');
  const a=document.createElement('a');a.download=t.title.replace(/[^a-z0-9]+/gi,'-')+'.html';
  a.href=URL.createObjectURL(new Blob([html],{type:'text/html'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000)
 }catch(e){alert(e.message)}finally{b.textContent='Save trip as HTML';b.disabled=false}
}
start();

