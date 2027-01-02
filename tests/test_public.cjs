// Check the exact file that Pages serves, without requiring access to the family library.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, '..', 'index.html'), 'utf8');
const readFeed = (page, id) => {
  const marker = '<script id="' + id + '" type="application/json">';
  assert.ok(page.includes(marker), 'Missing ' + id);
  return JSON.parse(page.split(marker)[1].split('</script>')[0]);
};
const visits = readFeed(html, 'tripFeed');
const images = readFeed(html,'photoFeed');
// Site labels are ours. Authored captions and activity titles are verbatim.
// Packed map coordinates can contain incidental word matches in base64.
const chrome=html.replace(/"grid":"[A-Za-z0-9+/=]+"/g,'').replace(/<script id="photoFeed" type="application\/json">[\s\S]*?<\/script>/,'');
assert.doesNotMatch(chrome,/strava/i);
assert.ok(chrome.includes('Where we <i>went</i>') && chrome.includes('Fit all routes'));
assert.ok(chrome.includes('See adventure') && chrome.includes('See adventures'));
assert.doesNotMatch(chrome,/Open album|>Stories</i);
if(process.argv.includes('--maps-only'))assert.deepEqual(images,[]);
if(process.argv.includes('--index-photos'))assert.ok(Object.keys(images.cards).length>0);
assert.ok(visits.length, 'The family homepage must contain mapped visits.');
if (process.argv.includes('--maps-only')) {
  assert.ok(visits.every(t=>t.media.length===0), 'A default build must exclude all media.');
}
if (process.argv.includes('--reviewed-media')) {
  assert.ok(visits.some(t=>t.media.length>0), 'A reviewed build must include a verified album.');
}
assert.ok(!/\b(?:mom|dad)\b/i.test(chrome), 'Use Susan and John throughout the family homepage and embedded stories.');
assert.doesNotMatch(html, /Review groupings|groupReview|Edit Adventures\.csv/i, 'Keep trip editing out of the website.');
assert.ok(!html.includes('Private preview') && !html.includes('file:///'));
assert.doesNotMatch(html, /id="filters"|class="(?:tripStamp|cardMap)"|Short stops|Featured adventure/);
assert.ok(!html.includes("data/development/media/") && !html.includes("document.currentScript.library="));
const ids = new Set();
const image = /^https:\/\/d1sv1htalr3poi\.cloudfront\.net\/photos\/v1\/[a-f0-9]{64}\.jpg$/;
const counts = new Map();
for (const visit of visits) {
  assert.match(visit.id, /^family-visit-[a-z0-9-]+$/);
  assert.ok(!ids.has(visit.id));
  ids.add(visit.id);
  counts.set(visit.id,visit.media.length);
  assert.ok(!('links' in visit));
  if (!visit.media.length) assert.ok(!('cover' in visit));
  else {
    assert.match(visit.cover,image);
    assert.deepEqual(visit.media.filter(m=>'poster' in m).map(m=>m.poster),[visit.cover]);
  }
  for (const m of visit.media) {
    assert.ok(Object.keys(m).every(k=>['title','src','thumb','poster','at','routeIndex'].includes(k)));
    assert.match(m.src,image);
    assert.match(m.thumb,image);
    assert.ok(typeof m.title==='string' && m.title.length<=500);
    assert.doesNotMatch(m.title,/[/\\]|\S+\.(?:jpg|jpeg|heic|heif|png|webp|avif|tiff?)\b|\b(?:IMG|DSC|PXL)[_ -]?\d{3,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}/i);
    assert.ok(m.at===null || (Number.isFinite(m.at) && m.at>=0 && m.at<=1));
    if ('routeIndex' in m) assert.ok(Number.isInteger(m.routeIndex) && visit.tracks[m.routeIndex]);
  }
  assert.ok(visit.tracks.length > 0);
  for (const leg of visit.tracks) {
    assert.ok(leg.length >= 2);
    assert.ok(leg.every(p => p.length === 4 && p[3] === null), 'Unexpected recording timestamps.');
  }
}
const authored=readFeed(html,'mapFeed');
// Test the same name in the map-only and photo builds independently of local IDs.
const indexSource=chrome.slice(chrome.indexOf('let indexedSource'),chrome.indexOf('function changeScene('));
const albumIndex=new Function('data',indexSource+'\nreturn {tripIndex,datedTrips,albumName,namedAlbum,albumLinks,mapHash,mapPath,tripForHash}');
const site=albumIndex([...visits,...authored.map(t=>({...t,date:t.month||''}))]);
const dated=site.datedTrips();
assert.equal(site.tripIndex().length,new Set(dated.map(t=>t.destination||t.id)).size);
for(const t of dated){
 const name=site.albumName(t.id);
 assert.match(name,/^[a-z0-9]+(?:_[a-z0-9]+)*$/);
 assert.equal(site.namedAlbum('#album/'+name),t);
 assert.equal(site.namedAlbum('#adventure/'+name),t);
 if(t.title==='Bastrop & Austin')assert.equal(name,'bastrop_and_austin');
 if(t.title==='Bogotá')assert.equal(name,'bogota');
}
assert.equal(site.namedAlbum('#album/unknown/album'),null);
const crossing={id:'c5',title:'Cycling Across America',summary:{
 parts:[],stories:[],ride:{id:'c5-ride',title:'Cycling Across America · John’s ride'}
}};
const cycling=albumIndex([crossing]);
assert.equal(cycling.namedAlbum('#adventure/cycling_across_america'),crossing);
assert.equal(cycling.albumName('c5-ride'),'cycling_across_america_johns_ride');
const repeats=[
 {id:'c1',title:'Corsica',date:'2018-10-13'},
 {id:'c2',title:'Corsica',date:'2024-07-22'},
 {id:'c3',title:'Hawaiʻi',date:'2024-08-01'},
 {id:'c4',title:'Hawaii',date:'2024-11-01'},
];
for(const order of [repeats,[...repeats].reverse()]){
 const names=albumIndex(order);
 assert.equal(names.namedAlbum('#album/corsica_2018'),repeats[0]);
 assert.equal(names.namedAlbum('#album/corsica_2024'),repeats[1]);
 assert.equal(names.namedAlbum('#album/hawaii_2024_08'),repeats[2]);
 assert.equal(names.namedAlbum('#album/hawaii_2024_11'),repeats[3]);
}
// Test the actual link resolver bundled for Pages, including old bookmarks.
const findTrip=site.tripForHash;
for(const t of site.albumLinks().source){
 const hash=site.mapHash(t);
 assert.match(hash,/^#where_we_went\/[a-z0-9_]+$/);
 assert.equal(site.albumLinks().maps.get(site.mapPath(hash)[1]),t);
 if(t.seasonal)assert.ok(hash.includes(t.date.replaceAll('-','_')));
 if(t.title==='Bastrop & Austin')assert.equal(hash,'#where_we_went/bastrop_and_austin');
}
assert.equal(site.mapPath('#where_we_went/bad/../path'),null);
for(const t of site.albumLinks().source)assert.equal(findTrip('#trip/'+t.id),t);
for(const [id,title] of [['67a09ae241717a35','Cycling Central Europe'],['33d4e65efb07ecaa','Bastrop & Austin'],['e8cd267688008c12','Bogotá'],['5f5f1c027baee5d7','Paso Robles by Tandem']]){
  if(visits.some(t=>t.title===title))assert.equal(findTrip('#trip/family-visit-'+id)?.title,title);
}
const known=new Set(ids);
for(const v of [...visits,...authored])assert.ok(v.region.trim(),'Each adventure needs a location.');
for(const v of authored){
  assert.ok(!known.has(v.id),'A location pin duplicated an existing adventure.');
  known.add(v.id);
  assert.ok(v.pin.length===2&&v.pin.every(Number.isFinite));
  assert.ok(Math.abs(v.pin[0])<=90&&Math.abs(v.pin[1])<=180);
  assert.ok(!('media' in v||'tracks' in v||'cover' in v||'links' in v));
  assert.match(v.month,/^(?:\d{4}-\d{2})?$/);
}
if(!Array.isArray(images)){
  assert.deepEqual(Object.keys(images).sort(),[...('about' in images?['about']:[]),'base','cards','checksum']);
  assert.equal(images.base,'https://d1sv1htalr3poi.cloudfront.net/photos/v1/');
  const hex=/^[a-f0-9]{64}$/;
  if('about' in images){
    assert.ok(Array.isArray(images.about)&&images.about.length===3);
    for(const sha of images.about)assert.match(sha,hex);
  }
  assert.match(images.checksum,hex);
  for(const [id,album] of Object.entries(images.cards)){
    assert.ok(known.has(id));
    assert.deepEqual(Object.keys(album).sort(),['cover','pictures']);
    assert.match(album.cover,hex);
    assert.ok(album.pictures.length);
    for(const m of album.pictures){
      const located='lat' in m||'lon' in m;
      if('video' in m)assert.equal(m.video,true);
      assert.deepEqual(Object.keys(m).sort(),['activityTitle','caption','src','thumb',...(m.video?['video']:[]),...(located?['lat','lon']:[])].sort());
      for(const sha of [m.thumb,m.src])assert.match(sha,hex);
      for(const text of [m.caption,m.activityTitle]){
        assert.equal(typeof text,'string');
        assert.doesNotMatch(text,/\b(?:AKIA|ASIA)[A-Z0-9]{16}|\b(?:access[_ -]?token|secret[_ -]?key)\s*[:=]/i)
      }
      if(located){
        assert.ok(Number.isFinite(m.lat)&&Math.abs(m.lat)<=90);
        assert.ok(Number.isFinite(m.lon)&&Math.abs(m.lon)<=180)
      }
    }
  }
}else assert.deepEqual(images,[]);
assert.ok(!html.includes('TheLongWaySync')&&!html.includes('/Users/'));
const encoded = html.split('frame.srcdoc=')[1].split(';\n})();')[0];
const frame = JSON.parse(encoded);
assert.ok(!frame.includes('href="Library.html"'));
const sections = readFeed(frame, 'feed');
for (const visit of sections.flat()) {
  assert.ok(visit.url.startsWith('index.html#trip/'));
  assert.equal(visit.media,counts.get(visit.url.split('#trip/')[1]));
  assert.ok(ids.delete(visit.url.split('#trip/')[1]), 'Unknown or repeated visit');
}
assert.equal(ids.size, 0, 'Some visits are unreachable from the destination index.');
// Both copied links and visits redrawn by the map filters use readable URLs.
const rewrite=frame.slice(frame.indexOf('let lastPlace,linked='),frame.indexOf("if(window.name==='familyPlaces'&&window.parent!==window)window.addEventListener"));
const links=sections.flat().map(v=>({getAttribute:()=>v.url}));
new Function('root','sections','names',rewrite+'\nlinkMaps(names)')({querySelectorAll:()=>links},sections,site.albumLinks().mapNames);
sections.flat().forEach((v,i)=>{
 assert.equal(links[i].href,v.url);
 assert.match(v.url,/^index\.html#where_we_went\/[a-z0-9_]+$/)
});
const source = fs.readFileSync(path.join(__dirname, '..', 'src', 'icons.js'), 'utf8');
const {icon, glyph} = new Function(source + '\nreturn {icon,glyph}')();
const names = ['All', 'Mixed', 'Downhill', 'Cross-country', 'Snowshoe', 'Hiking', 'Cycling'];
assert.equal(new Set(names.map(icon)).size, names.length);
for (const name of names) {
  assert.ok(Object.hasOwn(glyph, name) && glyph[name].length > 0);
  assert.ok(html.includes(glyph[name]) && frame.includes(glyph[name]), 'Outdated icon for ' + name);
}
const backToTop = fs.readFileSync(path.join(__dirname,'..','src','backToTop.js'),'utf8').trim();
for (const page of [html, frame]) {
  assert.ok(page.includes(backToTop), 'Rebuild both the journal and its destination map.');
  for (const match of page.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(match[1]);
}
// Scrolling to the header must leave the current adventure and history alone.
for (const [height,reduce] of [[844,false],[720,true]]) {
  const events={}, button={setAttribute(key,value){this[key]=value}};
  const brand={focus(options){this.focused=options.preventScroll}};
  const header={append(el){assert.equal(el,button)},querySelector:s=>s==='.brand'?brand:null};
  const doc={querySelector:s=>s==='header'?header:null,createElement:()=>button};
  const win={scrollY:0,innerHeight:height,addEventListener(key,fn){events[key]=fn},
    matchMedia:()=>({matches:reduce}),scrollTo(options){this.scrolled=options}};
  new Function('document','window','icon',backToTop)(doc,win,icon);
  assert.equal(button['aria-label'],'Back to top');
  assert.equal(button.hidden,true);
  win.scrollY=height;
  events.scroll();
  assert.equal(button.hidden,false);
  win.innerHeight+=100;
  events.resize();
  assert.equal(button.hidden,true);
  win.scrollY=height*3;
  events.scroll();
  assert.equal(button.hidden,false);
  button.onclick();
  assert.ok(brand.focused);
  assert.deepEqual(win.scrolled,{top:0,behavior:reduce?'instant':'smooth'});
  win.scrollY=0;
  events.scroll();
  assert.equal(button.hidden,true);
}
console.log('Public homepage verified with ' + visits.length + ' visits and seven distinct activity icons.');
