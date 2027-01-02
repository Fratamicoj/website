function hasMapPoint(m){
 return m.at!=null||(m.how==='Multiple passes'&&valid([m.lat,m.lon]))
}
function photo(t,index,selection){
 const list=selection||t.media.slice();
 if(!selection&&t.cover&&(!t.routes||!t.media.length)&&!t.media.some(m=>m.src===t.cover||m.poster===t.cover))list.push({src:t.cover,title:t.title,at:0});
 let p=list[(index+list.length)%list.length];if(!p)return;
 let i=list.indexOf(p);
 setPhotoLink(t,p,selection?t.media.indexOf(p):i,selection);
 $('big').innerHTML='<'+(p.video?'video controls playsinline':'img alt="'+esc(p.title)+'"')+' src="'+esc(p.src)+'">'+(p.video?'</video>':'');
 const activity=p.activityTitle&&p.activityTitle!==p.title?p.activityTitle:'';
 const details=[(i+1)+' of '+list.length,t.title];
 if(real(p.time)&&Number.isFinite(new Date(+p.time).getTime())){
  details.push(new Date(+p.time).toLocaleString(undefined,{year:'numeric',month:'short',day:'numeric',
   hour:'numeric',minute:'2-digit',timeZoneName:'short'}))
 }
 $('caption').innerHTML='<b>'+esc(p.title)+'</b>'+(activity?'<div class="activityTitle">'+esc(activity)+'</div>':'<br>')+
  '<span class="note">'+details.map(s=>esc(s)).join(' &nbsp;·&nbsp; ')+'</span>';
 // Only the recorded photo location belongs here. A nearby point on the route is a separate action.
 if(valid([p.lat,p.lon])){
  const lat=+p.lat,lon=+p.lon;
  const link=document.createElement('a');
  link.className='under';link.target='_blank';link.rel='noopener noreferrer';
  link.href='https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(lat+','+lon);
  link.textContent=lat.toFixed(5)+', '+lon.toFixed(5);
  link.title='Open photo coordinates in Google Maps';
  $('caption').append(link)
 }
 if(trip===t&&p.routeIndex!=null){
 const locate=document.createElement('button');locate.className='under';locate.textContent=hasMapPoint(p)?'Show on map':'See route';
 locate.onclick=()=>{$('light').close();choose(p.routeIndex,t.media.indexOf(p));$('mapPanel').scrollIntoView({block:'center'})};$('caption').append(locate)
 }
 $('back').disabled=$('forward').disabled=list.length===1;
 $('back').onclick=()=>photo(t,i-1,selection);$('forward').onclick=()=>photo(t,i+1,selection);if(!$('light').open)$('light').showModal()
}
// Use the album order, even in a filtered route or replay. Private video clips
// must not change the numbering of the photos in the hosted gallery.
let photoView=null;
function setPhotoLink(t,p,i,selection){
 const album=p.albumIndex!=null?trip:t;
 const index=p.albumIndex??i;
 if(!album?.media[index])return;
 const current=photoPath(location.hash);
 let page=current?.page||location.hash;
 if(!/^#(?:adventure|where_we_went|replay)\//.test(page)){
  if(!album.id)return;
  page=mapHash(album)
 }
 let number=0;
 for(let j=0;j<=index;j++)if(!!album.media[j].video===!!p.video)number++;
 const hash=page+(p.video?'/video/':'/photo/')+number;
 photoView={page,album,selection,parent:current?history.state?.photoParent:location.hash};
 // Browsing changes one history entry. Back returns to the untouched page.
 if(current)replaceHash(hash);
 else try{history.pushState({...history.state,photoParent:location.hash},'',hash)}catch{}
}
function openLinkedPhoto(t,restorePosition=true,selection){
 const link=photoPath(location.hash);
 if(!link)return;
 const album=t.albumPhotos&&!t.media.length?{...t,cover:'',media:t.albumPhotos}:t;
 let number=0;
 const index=album.media.findIndex(m=>!!m.video===link.video&&String(++number)===link.number);
 if(index<0){
  replaceHash(link.page);
  light.close();
  return
 }
 // On a fresh link, closing should leave the viewer beside that thumbnail.
 if(restorePosition&&link.page.startsWith('#adventure/')){
  const selector=t.albumPhotos?'#returnVisits [data-image="'+index+'"]':'#album [data-index="'+index+'"]';
  const tile=document.querySelector(selector);
  tile?.scrollIntoView({block:'center',behavior:'instant'});
  tile?.focus({preventScroll:true})
 }
 const position=selection?.indexOf(album.media[index])??-1;
 if(position>=0)photo(album,position,selection);
 else photo(album,index)
}
function syncPhotoView(previousHash){
 if(!photoView)return false;
 const before=photoPath(previousHash),link=photoPath(location.hash);
 const samePage=hash=>hash===photoView.page||hash===photoView.parent;
 if(link?.page===photoView.page&&samePage(before?.page||previousHash))openLinkedPhoto(photoView.album,false,photoView.selection);
 else if(before?.page===photoView.page&&samePage(location.hash))light.close();
 else{photoView=null;return false}
 return true
}
const light=$('light');
light.onclose=()=>{
 if(light.open)return;
 $('big').replaceChildren();
 const link=photoPath(location.hash);
 if(!link||link.page!==photoView?.page)return;
 if(history.state?.photoParent!=null)history.back();
 else replaceHash(link.page)
};
// The dialog receives backdrop clicks. The empty margins around an image
// belong to its frame, so taps there also dismiss it without catching controls.
const outsidePhoto=target=>target===light||target===$('big');
let outsideStart=false;
light.onpointerdown=e=>{outsideStart=outsidePhoto(e.target)};
light.onclick=e=>{if(outsideStart&&outsidePhoto(e.target))light.close()};
$('light').onkeydown=e=>{if(e.key==='ArrowLeft')$('back').click();if(e.key==='ArrowRight')$('forward').click()};
let slideStart=null;
$('big').addEventListener('touchstart',e=>{
 slideStart=e.touches.length===1&&e.target.tagName==='IMG'?[e.touches[0].clientX,e.touches[0].clientY]:null
},{passive:true});
$('big').addEventListener('touchend',e=>{
 if(!slideStart)return;
 let dx=e.changedTouches[0].clientX-slideStart[0],dy=e.changedTouches[0].clientY-slideStart[1];
 slideStart=null;
 if(Math.abs(dx)>52&&Math.abs(dx)>Math.abs(dy)*1.65)$(dx>0?'back':'forward').click()
},{passive:true});
