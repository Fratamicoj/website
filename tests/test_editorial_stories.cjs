const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const root=path.resolve(__dirname,'..');
const metadata=JSON.parse(fs.readFileSync(path.join(root,'data/editorial-stories.json'),'utf8'));
const homepage=fs.readFileSync(path.join(root,'index.html'),'utf8');
const embedded=homepage.split('<script id="editorialFeed" type="application/json">')[1];
assert.ok(embedded,'Missing published editorial feed');
assert.deepEqual(JSON.parse(embedded.split('</script>')[0]),metadata,'Rebuild the homepage with the reviewed stories');
const feed={textContent:JSON.stringify(metadata)};
const escape=s=>String(s).replace(/[&<>"']/g,x=>'&#'+x.charCodeAt(0)+';');
const rows=[
 {id:'islands',title:'Canary Islands',date:'2026-04-22'},
 {id:'rivers',title:'Cycling Central Europe',date:'2026-09-14'},
 {id:'corsica-old',title:'Cycling Corsica',date:'2018-10-12'},
 {id:'corsica-new',title:'Cycling Corsica',date:'2024-07-12'},
 {id:'mammoth',title:'Mammoth Lakes',date:'2016-01-01',summary:{section:'place'}},
 {id:'mammoth-day',title:'Mammoth Lakes',date:'2026-01-01'},
 {id:'demo',title:'Cycling Corsica',date:'2018-10-12',demo:true}
];
const context=vm.createContext({
 URL,data:rows,$:id=>id==='editorialFeed'?feed:null,
 esc:escape,icon:()=>'',datedTrips:()=>rows.filter(r=>!r.demo),
 albumName:id=>id,adventureHash:id=>'#adventure/'+id
});
vm.runInContext(fs.readFileSync(path.join(root,'src/editorial-stories.js'),'utf8'),context);
assert.match(context.editorialIntro(rows[0]),/type 2 fun/);
assert.match(context.editorialIntro(rows[1]),/Rhine.*Danube/);
assert.match(context.editorialIntro(rows[2]),/Calanche/);
assert.match(context.editorialIntro(rows[3]),/2024/);
assert.match(context.editorialIntro(rows[4]),/Forest Service/);
assert.equal(context.editorialIntro(rows[5]),'');
assert.equal(context.editorialIntro(rows[6]),'');
assert.equal(context.editorialIntro({title:'Cycling Corsica',date:'2023-07-01'}),'');
assert.equal(context.editorialIntro({title:'Canary Islands',date:'2025-04-22'}),'');
const latest=context.annualReviewMarkup('2026',true);
assert.match(latest,/<details class="yearReview" open>/);
assert.match(latest,/2026 <i>highlights/);
assert.match(latest,/<ul class="yearHighlightList">/);
assert.match(latest,/<li><strong>3,800 miles across America<\/strong><span class="yearStoryText">John rode/);
assert.doesNotMatch(latest,/<article|<h3>|yearHighlightLead/);
assert.match(latest,/#adventure\/rivers/);
assert.match(latest,/#adventure\/mammoth/);
assert.doesNotMatch(latest,/#adventure\/undefined|#adventure\/mammoth-day/);
const older=context.annualReviewMarkup('2025');
assert.match(older,/<details class="yearReview">/);
assert.match(older,/Watch our 2025 year in review/);
assert.match(older,/https:\/\/youtu\.be\/S6-fRKCyQAo/);
const y2024=context.annualReviewMarkup('2024');
assert.match(y2024,/Susan enjoyed a trip to Rwanda and Kenya with Lauren\./);
assert.match(y2024,/<li><strong>The Mont Blanc circuit<\/strong><span class="yearStoryText">We hiked/);
assert.doesNotMatch(y2024,/yearReviewIntro|year-end films|traditional letter|John and Susan/);
assert.doesNotMatch(older,/yearReviewIntro|yearReviewHeadline|yearHighlightList/);
assert.equal(context.annualReviewMarkup('1901'),'');
const template=fs.readFileSync(path.join(root,'src/page.html'),'utf8');
const galleryMarkup=template.slice(template.indexOf('<main id="trips">'),template.indexOf('</main>',template.indexOf('<main id="trips">')));
assert.doesNotMatch(galleryMarkup,/id="remainingYearReviews"/);
assert.doesNotMatch(template,/id="yearInReview"/);
const tripFilms=JSON.parse(fs.readFileSync(path.join(root,'src/highlights.json'),'utf8'));
assert.equal(tripFilms.filter(f=>f.youtube==='lt7Rd1b-cLI').length,2);
assert.ok(tripFilms.some(f=>f.trip==='Hiking the Tour du Mont Blanc'&&f.youtube==='V9sFEgCQF7s'));
const sources=new Set(metadata.sources.map(s=>s.id));
const tripKeys=new Set();
for(const t of metadata.trips){
 assert.ok(sources.has(t.source),t.title);
 assert.equal([Boolean(t.month),Boolean(t.year),['overview','collection'].includes(t.scope)].filter(Boolean).length,1,t.title);
 const key=[t.title,t.month||t.year||t.scope].join('/');
 assert.ok(!tripKeys.has(key),key);tripKeys.add(key);
}
const {feed:albums}=JSON.parse(fs.readFileSync(path.join(root,'public-albums/index.json'),'utf8'));
const groups=[...new Set(albums.map(t=>t.destination).filter(Boolean))]
 .map(title=>({title,returns:albums.filter(t=>t.destination===title)})).filter(g=>g.returns.length>1);
for(const t of [...albums,...groups]){
 const matches=metadata.trips.filter(row=>context.editorialMatch(row,t));
 assert.equal(matches.length,1,t.title+' '+(t.date||'collection'));
 assert.ok(matches[0].summary?.trim(),t.title);
 assert.equal(context.editorialIntro(t),matches[0].summary);
}
for(const year of metadata.years){
 assert.ok(sources.has(year.source),String(year.year));
 for(const item of year.items){
  if(!item.trip)continue;
  const key=[item.trip.title,item.trip.month||item.trip.year||item.trip.scope].join('/');
  assert.ok(tripKeys.has(key),key);
 }
}
for(const file of ['data/adventure-stories.md','data/editorial-stories.json']){
 const s=fs.readFileSync(path.join(root,file),'utf8');
 assert.doesNotMatch(s,/[\w.+-]+@[\w.-]+\.[a-z]{2,}|\b\d{3}[-. ]\d{3}[-. ]\d{4}\b|mail\.google\.com|Harbor Drive/i)
}
console.log('Editorial stories: matching, year summaries, headline links, source keys, and contact-information checks passed.');

// Exercise the actual gallery renderer with annual reviews present, ensuring
// there is still exactly one timeline group per year and only one set of cards.
const elements={};
const element=()=>({
 children:[],classList:{toggle(){},add(){},remove(){}},attrs:{},
 append(...children){this.children.push(...children)},replaceChildren(){this.children=[]},
 get firstElementChild(){return this.children[0]},
 setAttribute(k,v){this.attrs[k]=v},scrollIntoView(){this.scrolled=true},focus(){this.focused=true}
});
const get=id=>elements[id]??=element();
get('editorialFeed').textContent=JSON.stringify(metadata);
const galleryRows=Array.from({length:11},(_,i)=>({
 id:'island-'+i,title:'Island '+i,date:(2026-i)+'-07-01',placeOnly:true,region:'West',media:[]
}));
const galleryContext=vm.createContext({
 URL,$:get,data:galleryRows,searching:false,gridOrigin:null,galleryCards:new Map(),
 document:{createElement:element},esc:escape,icon:()=>'',tripIndex:()=>galleryRows,
 datedTrips:()=>galleryRows,albumName:id=>id,adventureHash:id=>'#adventure/'+id,
 groupTrip:t=>t,shortDate:t=>t.date,recurringLabel:()=>'',human:n=>String(n),
 linkYear:(mark,hash,jump)=>{mark.href=hash;mark.jump=jump},selectYear:()=>{},dragYears:()=>{}
});
vm.runInContext(fs.readFileSync(path.join(root,'src/editorial-stories.js'),'utf8'),galleryContext);
const atlas=fs.readFileSync(path.join(root,'src/atlas.js'),'utf8');
vm.runInContext(atlas.slice(atlas.indexOf('function cards()'),atlas.indexOf('// Each history entry')),galleryContext);
galleryContext.cards();
const gallery=get('cards'),rail=get('years');
assert.equal(gallery.children.length,13);
assert.equal(rail.children.length,13);
for(const {year} of metadata.years){
 const index=rail.children.findIndex(mark=>mark.textContent===String(year));
 assert.match(gallery.children[index].firstElementChild.innerHTML,/<details class="yearReview" open>/,String(year));
}
assert.equal(gallery.children[0].className,'yearSection');
assert.match(gallery.children[0].children[0].innerHTML,/2026 <i>highlights/);
assert.equal(gallery.children[0].children[1].className,'yearGroup');
assert.equal(gallery.children[0].children[1].children.length,1);
assert.doesNotMatch(latest,/See adventure/);
assert.match(latest,/<a href="#adventure\/rivers">A change of rivers/);
for(const [i,year] of [[11,'2014'],[12,'2013']]){
 const section=gallery.children[i],summary={...element(),parentElement:{open:false}};
 assert.equal(rail.children[i].href,'#adventures/'+year);
 assert.equal(section.children.length,1);
 assert.ok(section.firstElementChild.innerHTML.includes(year+' <i>highlights'));
 section.querySelector=selector=>selector==='summary'?summary:null;
 rail.children[i].jump();
 assert.ok(summary.focused&&summary.parentElement.open&&section.scrolled);
}
rail.children[0].jump();
assert.ok(gallery.children[0].scrolled);
assert.ok(gallery.children[0].children[1].firstElementChild.focused);
galleryContext.searching=true;
get('find').value='Island';
galleryContext.cards();
assert.ok(rail.hidden);
assert.equal(gallery.children.length,11);
console.log('Integrated gallery: one group per year, correct year-card focus, no duplicate recap.');
const places=fs.readFileSync(path.join(root,'src/places.js'),'utf8');
const playbackContext=vm.createContext({URL,location:new URL('file:///website/index.html'),esc:escape,$:()=>({textContent:JSON.stringify(tripFilms)})});
vm.runInContext(places.slice(0,places.indexOf('// A trip can have a named place')),playbackContext);
const trip={title:'Cycling Corsica',date:'2024-07-01'};
assert.equal(tripFilms.filter(f=>f.trip==='East Africa').length,1);
assert.match(playbackContext.tripHighlights(trip),/Watch video/);
assert.match(playbackContext.tripHighlights(trip),/https:\/\/www.youtube.com\/watch\?v=lt7Rd1b-cLI/);
assert.doesNotMatch(playbackContext.tripHighlights(trip),/PreviewHighlights|<iframe/);
playbackContext.location=new URL('https://fratamicoadventures.com/');
assert.match(playbackContext.tripHighlights(trip),/<iframe .*youtube-nocookie\.com\/embed\/lt7Rd1b-cLI/);
assert.doesNotMatch(playbackContext.tripHighlights(trip),/Watch video/);
const matching=tripFilms.find(x=>x.trip===trip.title);
playbackContext.$=()=>({textContent:JSON.stringify([matching,matching])});
assert.equal((playbackContext.tripHighlights(trip).match(/<iframe /g)||[]).length,1);
assert.match(playbackContext.tripHighlights(trip),/class="singleFilm"/);
playbackContext.$=()=>({textContent:JSON.stringify([matching,matching,{...matching,youtube:'beMTyxv-FO0',title:'Second film',shape:'square'}])});
const grid=playbackContext.tripHighlights(trip);
assert.equal((grid.match(/<iframe /g)||[]).length,2);
assert.match(grid,/class="filmGrid"/);
assert.match(grid,/class="squareFilm"/);
const css=fs.readFileSync(path.join(root,'src/editorial-stories.css'),'utf8');
assert.match(css,/filmGrid\{display:grid/);
assert.match(css,/min-height:0/);
console.log('Video fallback: ordinary local link; hosted and server-preview pages still embed the original film.');
