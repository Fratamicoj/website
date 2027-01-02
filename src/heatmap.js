// A location gets at most one vote per local outing date, even across watches or laps.
function coveredDays(rows,uphill){
 const locations=new Map();
 for(const r of rows){
  for(const points of uphill?[r.cells,r.uphill]:[r.cells]){
   for(const [x,y] of points){
    const k=x+','+y;
    if(!locations.has(k))locations.set(k,{x,y,days:new Set()});
    locations.get(k).days.add(r.day)
   }
  }
 }
 return locations
}
const bands=[[1,'#64bbc1'],[2,'#93e1c3'],[4,'#f8d578'],[8,'#ff894e'],[16,'#ff5441']];
function drawHeat(art,rows,uphill,focus,origin){
 const locations=coveredDays(rows,uphill),pts=[...locations.values()];
 if(!pts.length){
  art.innerHTML='<p class="emptyHeat">No track segments in this view. Try including uphill sections.</p>';
  return
 }
 const width=640,height=450,cellSize={{cell}};
 // Weight the starting viewport by unique days. One distant ski area
 // should stay reachable with Fit all without shrinking the main mountain.
 const byX=[],byY=[];
 for(const p of pts)for(let i=0;i<p.days.size;i++){byX.push(p.x);byY.push(p.y)}
 byX.sort((a,b)=>a-b);byY.sort((a,b)=>a-b);
 const end=byX.length-1;
 function frame(trim){
  const i=Math.floor(end*trim),j=end-i;
  return {x:(byX[i]+byX[j])/2,y:(byY[i]+byY[j])/2,
          zoom:Math.min((width-60)/(byX[j]-byX[i]+3),(height-60)/(byY[j]-byY[i]+3))}
 }
 const whole=frame(0),core=frame(.065);
 const tight=focus&&core.zoom>whole.zoom*1.45;
 let {x,y,zoom}=tight?core:whole;
 if(tight)zoom*=.77;
 const strokes=bands.map(()=>[]);
 for(const p of pts){
  const n=p.days.size;
  const b=n>=16?4:n>=8?3:n>=4?2:n>=2?1:0;
  strokes[b].push('M'+p.x+' '+p.y+'h.01')
 }
 const paths=strokes.map((a,i)=>a.length?'<path d="'+a.join('')+'" stroke="'+bands[i][1]+'" fill="none" stroke-linecap="round"/>':'').join('');
 art.innerHTML='<svg class="coverage" role="img" aria-label="Number of distinct days on each part of the trail" viewBox="0 0 640 450"><g class="geoBase" pointer-events="none"></g><g class="heatInk">'+paths+'</g><g class="geoNames" pointer-events="none"></g></svg>'+
 '<div class="scaleBar"></div><output class="heatHint" hidden></output><div class="tools"><button type="button" aria-label="Zoom in">+</button><button type="button" aria-label="Zoom out">−</button><button type="button" aria-label="Fit all tracks">Fit all</button></div>';
 const svg=art.querySelector('svg'),layer=art.querySelector('.heatInk'),scale=art.querySelector('.scaleBar'),hint=art.querySelector('output');
 function position(){
  const w=width/zoom,h=height/zoom;
  layer.setAttribute('transform','translate(320,225) scale('+zoom+') translate('+(-x)+','+(-y)+')');
  layer.setAttribute('stroke-width',Math.max(1.47,2.1/zoom));
  const m=[10,25,50,100,200,500,1000,2000,5000,10000].filter(n=>n<125*cellSize/zoom).pop()||10;
  scale.style.width=(m/cellSize/w*100)+'%';
  scale.textContent=m>=1000?m/1000+' km':m+' m';
  hint.hidden=true;
  if(origin){
   const [a,b]=origin,north=111195/cellSize,east=north*Math.cos(a*Math.PI/180);
   const project=([lat,lon])=>[320+((lon-b)*east-x)*zoom,225+((a-lat)*north-y)*zoom];
   const inverse=(u,v)=>[a-((v-225)/zoom+y)/north,b+((u-320)/zoom+x)/east];
   TrailMap.update(art.parentElement,TrailMap.viewport(width,height,project,inverse,true),resortRuns)
  }
 }
 function changeZoom(factor){
  zoom=Math.max(whole.zoom,Math.min(Math.max(whole.zoom*8,12),zoom*factor));
  if(zoom===whole.zoom){x=whole.x;y=whole.y}
  position()
 }
 const tools=art.querySelectorAll('.tools button');
 tools[0].onclick=()=>changeZoom(1.6);tools[1].onclick=()=>changeZoom(1/1.6);
 tools[2].onclick=()=>{x=whole.x;y=whole.y;zoom=whole.zoom;position()};
 const at=e=>{const rect=svg.getBoundingClientRect();return [(e.clientX-rect.left)*width/rect.width,(e.clientY-rect.top)*height/rect.height]};
 let drag=null;
 svg.onpointerdown=e=>{if(e.button!==0)return;drag=at(e);svg.setPointerCapture(e.pointerId)};
 svg.onlostpointercapture=()=>{drag=null};
 svg.onpointerleave=()=>{hint.hidden=true};
 svg.onpointermove=e=>{
  const [px,py]=at(e);
  if(drag){
   x-=(px-drag[0])/zoom;y-=(py-drag[1])/zoom;drag=[px,py];position();return
  }
  const u=Math.round(x+(px-320)/zoom),v=Math.round(y+(py-225)/zoom);
  let nearest=Infinity,match;
  const r=Math.min(12,Math.ceil(6/zoom));
  for(let i=-r;i<=r;i++)for(let j=-r;j<=r;j++){
   const p=locations.get((u+i)+','+(v+j)),d=i*i+j*j;
   if(p&&d<nearest){match=p;nearest=d}
  }
  hint.hidden=!match;
  if(match){
   hint.textContent=qty(match.days.size,'day')+' here';
   hint.style.left=Math.min(78,Math.max(22,px/width*100))+'%';
   hint.style.top=Math.max(15,py/height*100)+'%'
  }
 };
 position()
}

function recurring(vs){
 const node=document.createElement('section');node.className='frequent';node.place=vs[0].name;
 const parts=vs[0].name.split(' '),last=parts.pop(),seasons=[...new Set(vs.map(v=>v.season))];
 node.innerHTML='<div class="wrap feature"><div><div class="eyebrow">'+(vs[0].region?h(vs[0].region)+' &nbsp; · &nbsp; ':'')+'Recurring adventure &nbsp; / &nbsp; '+qty(count(vs),'outing')+'</div><h1>'+h(parts.join(' '))+' <i>'+h(last)+'</i></h1><div class="mapPeriods"><div class="mapSeasons" role="group" aria-label="Season"></div><div class="mapYears" role="group" aria-label="Season year"></div></div><div class="sports" role="group" aria-label="Activity"></div><div class="count" aria-live="polite"></div><div class="visits"></div></div><div class="heatBox"><div class="heatTop"><span>Days on the trail</span><label><input type="checkbox"> Include uphill sections</label></div><div class="art heroArt"></div>'+TrailMap.controls+'<div class="heatLegend"></div><div class="artcaption"></div></div></div>';
 const highlights=vs[0].highlights;
 if(highlights){
  const intro=document.createElement('p');intro.className='placeIntro';intro.textContent=highlights.intro;
  node.querySelector('h1').after(intro);
  const stories=document.createElement('div');stories.className='wrap placeStories';
  stories.innerHTML=highlights.stories.map((story,i)=>story.milestones?cyclingStory(story,h):
   '<article><small>0'+(i+1)+'</small><h2>'+h(story.title)+'</h2><p>'+h(story.body)+'</p></article>').join('');
  node.append(stories)
 }
 const el=s=>node.querySelector(s),field=el('.mapSeasons'),timeline=el('.mapYears'),sports=el('.sports'),art=el('.heroArt'),list=el('.visits');
 const up=el('input'),caption=el('.artcaption');
 const defaultSeason=seasons.includes('Winter')?'Winter':seasons[0];
 let season=defaultSeason,year='',sport='Downhill';
 const placeKey=encodeURIComponent(node.place);
 function periodRoute(period){
  const query=new URLSearchParams({season,sport});
  if(period)query.set('year',String(period).slice(0,4));
  return 'places/'+placeKey+'?'+query
 }
 function savePeriod(){
  const familyRoute=periodRoute(year);
  if(window.name==='familyPlaces'&&parent!==window)parent.postMessage({familyRoute},'*');
  else location.hash=familyRoute
 }
 node.openPeriod=query=>{
  const params=new URLSearchParams(query);
  const next=seasons.includes(params.get('season'))?params.get('season'):defaultSeason;
  const period=vs.find(v=>v.season===next&&String(v.year).slice(0,4)===params.get('year'))?.year||'';
  const activity=params.get('sport')==='Biking'?'Cycling':params.get('sport')||'Downhill';
  if(season===next&&year===period&&sport===activity)return;
  season=next;year=period;sport=activity;draw()
 };
 const order=['Downhill','Cross-country','Snowshoe','Hike & walk','Cycling'];
 el('.heatLegend').innerHTML=bands.map(([n,color],i)=>'<span><i style="background:'+color+'"></i>'+(i===0?'1':i===bands.length-1?n+'+':n+'–'+(bands[i+1][0]-1))+'</span>').join('')+' days';
 function draw(){
  const group=vs.filter(v=>v.season===season),years=[...new Set(group.map(v=>v.year))];
  const choice=group.filter(v=>!year||v.year===year);
  const available=[...new Set(choice.flatMap(v=>v.heat.map(a=>a.sport)))];
  available.sort((a,b)=>(order.indexOf(a)+1||99)-(order.indexOf(b)+1||99));
  if(available.length===1||!available.includes(sport))sport='All';
  const keys=available.length>1?['All',...available]:['All'];
  field.innerHTML=seasons.map(s=>'<button aria-pressed="'+(s===season)+'">'+(s==='Summer'?'Summer &amp; fall':h(s))+'</button>').join('');
  field.querySelectorAll('button').forEach((btn,i)=>btn.onclick=()=>{
   season=seasons[i];year='';sport='All';draw();savePeriod();
   field.children[i].focus({preventScroll:true})
  });
  const periods=['',...years];
  const page=window.name==='familyPlaces'?'Journal.html':'';
  timeline.innerHTML=periods.map(y=>'<a href="'+page+'#'+h(periodRoute(y))+'"'+(y===year?' aria-current="location"':'')+'>'+h(y||'All years')+'</a>').join('');
  timeline.querySelectorAll('a').forEach((link,i)=>link.onclick=e=>{
   if(e.button>0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey)return;
   e.preventDefault();
   year=periods[i];draw();savePeriod();
   timeline.children[i].focus({preventScroll:true})
  });
  const active=timeline.children[periods.indexOf(year)];
  timeline.scrollLeft=active.offsetLeft+(active.offsetWidth-timeline.clientWidth)/2;
  sports.innerHTML=keys.map(s=>{
   const label=available.length===1?available[0]:s;
   const symbol=label==='Hike & walk'?'Hiking':label;
   return '<button aria-pressed="'+(sport===s)+'">'+icon(symbol)+h(label)+'</button>'
  }).join('');
  sports.querySelectorAll('button').forEach((b,i)=>b.onclick=()=>{sport=keys[i];draw();savePeriod();sports.querySelectorAll('button')[i].focus({preventScroll:true})});
  const selected=choice.map(v=>{
   const rows=v.heat.filter(a=>sport==='All'||a.sport===sport);
   return {...v,heat:rows,outings:rows.length}
  }).filter(v=>v.outings);
  const all=selected.flatMap(v=>v.heat),days=new Set(all.map(r=>r.day)).size;
  const alpine=all.some(r=>r.sport==='Downhill');
  el('.heatTop label').hidden=!alpine;
  const summary='One count per day in each {{cell}} m cell.'+(alpine&&!up.checked?' Estimated climbs hidden.':'');
  function display(rows=all,when=''){
   drawHeat(art,rows,up.checked,!when&&sport==='Downhill',vs[0].origin);
   caption.textContent=when||summary
  }
  up.onchange=()=>display();
  el('.count').textContent=qty(all.length,'outing')+'  ·  '+qty(days,'day')+'  ·  '+qty(selected.length,'visit');
  list.innerHTML=selected.map(visit).join(''); list.scrollTop=0;
  list.querySelectorAll('a').forEach((a,i)=>{
   a.title='Open the full visit with all activities';
   a.onmouseenter=a.onfocus=()=>display(selected[i].heat,selected[i].when);
   a.onmouseleave=a.onblur=()=>display()
  });
  display()
 }
 root.appendChild(node);draw()
}
