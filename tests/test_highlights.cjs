// Run the bundled page's renderers offline, including the version with a hosted photo gallery.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const read=p=>fs.readFileSync(path.join(__dirname,'..',p),'utf8');
// The source branch keeps the deployed HTML unchanged until the combined release.
const published=read('index.html');
const page=published.includes('id="highlightFeed"')?published:require('node:child_process').execFileSync(
 'python3',['-B','-c',[
  'from strava_sync import feed_html',
  'from processing.destinations import family_page',
  'print(family_page(feed_html([{"id":"demo", "title":"East Africa", "date":"2024-05-01"}]), "", public=True))'
 ].join('\n')],{cwd:path.resolve(__dirname,'..'),encoding:'utf8',maxBuffer:16*1024*1024});
const feed=id=>JSON.parse(page.split('<script id="'+id+'Feed" type="application/json">')[1].split('</script>')[0]);
const rows=feed('highlight');
assert.deepEqual(rows,JSON.parse(read('src/highlights.json')));
const cards=[...feed('trip'),...feed('map')].map(t=>({...t,date:t.month?t.month+'-01':t.date}));
const africa=cards.find(t=>t.title==='East Africa'&&t.date.startsWith('2024-05'));
assert.ok(africa);
const elements={};
const $=id=>elements[id]??={classList:{remove(){},add(){}},focus(){},querySelectorAll:()=>[],querySelector:$};
$('placeMap').querySelector('.areaFrame').querySelectorAll=()=>[{},{},{}];
const location=new URL('https://fratamicoadventures.com/');
const places=read('src/places.js').trim();
assert.ok(page.includes(places),'Rebuild the public page with the updated renderers.');
const api=new Function('$','location','document','window',[
 read('src/home.js'),places,
 'let wide=false,trip,selected,focusPhoto,filterPhotos,current,mapPhotoChoice;',
 'const tripIndex=()=>[],groupTrip=t=>t,TrailMap={controls:""},pan=()=>{},heroSrc=()=>"";',
 'const fromGallery=()=>true,chapterIndex=()=>0,icon=()=>"",visual=()=>"",galleryHash=()=>"#trips";',
 'return {highlightSource,tripHighlights,showPhotoCollection,showPlaceMap}'
].join('\n'))($,location,{querySelectorAll:()=>[]},{scrollTo(){}});
for(const row of rows){
 assert.ok(row.title.trim()&&api.highlightSource(row));
 if('shape' in row)assert.ok(row.youtube&&row.shape==='square');
 assert.deepEqual(Object.keys(row).sort(),['month',row.youtube?'youtube':'powerpoint','title','trip',...('shape' in row?['shape']:[])].sort());
 assert.equal(cards.filter(t=>t.title===row.trip&&t.date.startsWith(row.month+'-')).length,1);
 if(row.youtube)assert.ok(!read('examples/demo.html').includes(row.youtube));
}
$('highlightFeed').textContent=JSON.stringify(rows);
const render=api.tripHighlights,video=render(africa);
const film=rows.find(row=>row.trip===africa.title&&row.title==='Gorilla Rwanda 2024');
assert.ok(video.includes('https://www.youtube-nocookie.com/embed/'+film.youtube+'?playsinline=1'));
assert.match(video,/<figure class="squareFilm">/);
assert.match(page,/\.squareFilm iframe[^{]*\{aspect-ratio:1\}/);
assert.doesNotMatch(video,/<a |youtube\.com\/watch|target="_blank"/);
assert.match(video,/<iframe loading="lazy".*title="Gorilla Rwanda 2024".*referrerpolicy="strict-origin-when-cross-origin".*allowfullscreen/);
assert.doesNotMatch(video,/autoplay=1/);
assert.equal(render({...africa,id:'c24',date:'2024-05-25'}),video);
assert.equal(render({...africa,date:'2018-05-29'}),'');
assert.equal(render({...africa,title:'Cape Town'}),'');
const photo={title:'The trail',lat:1,lon:2};
api.showPhotoCollection({...africa,albumPhotos:[photo]});
const gallery=$('returnVisits').innerHTML;
assert.ok(gallery.includes(video)&&gallery.indexOf(video)<gallery.indexOf('class="collectionPhotos"'));
assert.match(gallery,/Open photo 1 · The trail/);
assert.match(page,/<div id="albumHighlights"><\/div>\s*<div class="row sectionTop albumTop">/);
assert.ok(page.includes("$('albumHighlights').innerHTML=tripHighlights(t)"));
api.showPlaceMap({...africa,pin:africa.pin||[0,0]});
const map=$('placeMap').innerHTML;
assert.ok(map.includes(video)&&map.indexOf(video)<map.indexOf('class="areaNext"'));
assert.ok(video.includes('origin='+encodeURIComponent(location.origin)));
location.href='file:///website/index.html#album/c36';
assert.match(render(africa),/PreviewHighlights\.command/);
assert.doesNotMatch(render(africa),/<iframe|<a |youtube\.com\/watch/);
location.href='http://127.0.0.1:53100/private-session/#album/c36';
const local=render({...africa,id:'c36',date:'2024-05-25'});
assert.match(local,/<iframe .*youtube-nocookie\.com\/embed\//);
assert.ok(local.includes('origin='+encodeURIComponent(location.origin)));
assert.doesNotMatch(local,/<a |youtube\.com\/watch|PreviewHighlights|private-session|playerPort/);
const deck={trip:africa.title,month:film.month,title:'Day <one> & two',powerpoint:'https://onedrive.live.com/embed?resid=example&em=2'};
$('highlightFeed').textContent=JSON.stringify([film,deck]);
const both=render(africa);
assert.equal(both.match(/<iframe /g).length,2);
assert.equal(both.match(/class="squareFilm"/g).length,1);
assert.match(both,/onedrive\.live\.com\/embed\?resid=example&#38;em=2/);
assert.match(both,/Day &#60;one&#62; &#38; two/);
assert.ok(api.highlightSource({powerpoint:'https://test.sharepoint.com/_layouts/15/Doc.aspx?action=embedview&sourcedoc=example'}));
for(const powerpoint of ['javascript:alert(1)','https://onedrive.live.com.bad.example/embed?a','https://onedrive.live.com@bad.example/embed?x','http://onedrive.live.com/embed?x','file:///slides.pptx']){
 assert.equal(api.highlightSource({powerpoint}),null);
}
assert.equal(api.highlightSource({youtube:'" onload="x'}),null);
console.log('Checked square inline video, Mac playback URLs, album placement, return visits, and PowerPoint embeds.');
