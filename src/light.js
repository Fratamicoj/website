function hasMapPoint(m){
 return m.at!=null||(m.how==='Multiple passes'&&valid([m.lat,m.lon]))
}
function photo(t,index){
 let list=t.media.slice();if(t.cover&&(!t.routes||!t.media.length)&&!t.media.some(m=>m.src===t.cover||m.poster===t.cover))list.push({src:t.cover,title:t.title,at:0});
 let p=list[(index+list.length)%list.length];if(!p)return;
 let i=list.indexOf(p);
 $('big').innerHTML='<'+(p.video?'video controls playsinline':'img alt="'+esc(p.title)+'"')+' style="width:100%;height:min(62svh,609px);object-fit:contain;background:#10211e" src="'+esc(p.src)+'">'+(p.video?'</video>':'');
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
 $('back').onclick=()=>photo(t,i-1);$('forward').onclick=()=>photo(t,i+1);if(!$('light').open)$('light').showModal()
}
$('light').onclose=()=>$('big').replaceChildren();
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
