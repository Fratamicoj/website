// Public editorial copy, deliberately separate from maps and media.
function editorialData(){
 try{return JSON.parse($('editorialFeed')?.textContent||'{}')}catch{return {}}
}
function editorialMatch(row,t){
 if(!t||t.demo||t.temporary)return false;
 if(![row.title,...(row.aliases||[])].includes(t.title))return false;
 if(row.scope==='overview')return t.section==='place'||t.summary?.section==='place'||!!t.visits;
 const month=t.date?.slice(0,7);
 return row.month?row.month===month:row.year?String(row.year)===month?.slice(0,4):false
}
function editorialIntro(t){
 return (editorialData().trips||[]).find(row=>editorialMatch(row,t))?.intro||''
}
function editorialIntroBlock(t){
 const intro=editorialIntro(t);
 return intro?'<p class="editorialIntro">'+esc(intro)+'</p>':''
}
// Render one short letter-derived introduction within its existing gallery year.
function annualReviewMarkup(year,expanded=false){
 const feed=editorialData(),entry=(feed.years||[]).find(y=>String(y.year)===String(year));
 if(!entry)return '';
 function link(item){
  if(!item.trip)return '';
  const row=(feed.trips||[]).find(r=>r.title===item.trip.title&&r.month===item.trip.month&&r.year===item.trip.year&&r.scope===item.trip.scope)||item.trip;
  const matches=datedTrips().filter(t=>editorialMatch(row,t));
  if(matches.length!==1||!albumName(matches[0].id))return '';
  return '<a href="'+esc(adventureHash(matches[0].id))+'">See adventure</a>'
 }
 const films=(entry.films||[]).map(f=>{
  let url;
  try{url=new URL(f.url)}catch{return ''}
  if(url.protocol!=='https:'||url.username||url.password||url.port)return '';
  if(!((url.hostname==='youtu.be'&&/^\/[\w-]{11}$/.test(url.pathname))||
       (url.hostname==='drive.google.com'&&/^\/file\/d\/[\w-]+\/view$/.test(url.pathname))))return '';
  return '<a href="'+esc(url.href)+'" target="_blank" rel="noopener noreferrer">'+esc(f.title)+' '+icon('next')+'</a>'
 }).filter(Boolean).join('');
 const items=entry.items||[];
 const stories=items.length?'<ul class="yearHighlightList">'+items.map(item=>{
  const adventure=link(item);
  return '<li><strong>'+esc(item.title)+':</strong> '+esc(item.body)+(adventure?' '+adventure:'')+'</li>'
 }).join('')+'</ul>':'';
 const headline=entry.headline?'<span class="yearReviewHeadline">'+esc(entry.headline)+'</span>':'';
 const intro=entry.intro?'<p class="yearReviewIntro">'+esc(entry.intro)+'</p>':'';
 return '<details class="yearReview"'+(expanded?' open':'')+'><summary><span class="yearReviewTitle">'+esc(year)+' <i>highlights</i></span>'+headline+'</summary><div class="yearReviewBody">'+intro+stories+(films?'<div class="annualFilms" aria-label="Year-in-review films">'+films+'</div>':'')+'</div></details>'
}
// Letters predating the recorded gallery, or from years without an album, still
// have a home here. Never invent gallery entries, and never show recaps twice.
function renderRemainingYearReviews(renderedYears,searching){
 const panel=$('remainingYearReviews');
 if(!panel)return;
 const years=(editorialData().years||[]).filter(y=>!renderedYears.includes(String(y.year))).sort((a,b)=>b.year-a.year);
 panel.hidden=searching||!years.length;
 panel.innerHTML=panel.hidden?'':'<details class="letterArchive"><summary>More annual highlights</summary>'+years.map(y=>annualReviewMarkup(y.year)).join('')+'</details>'
}
