// Exercise the same template functions as Pages with in-memory DOM elements.
// No browser, network, private library, credentials, or third-party packages.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const template=fs.readFileSync(path.join(__dirname,'../src/page.html'),'utf8');
const radios=[...template.matchAll(/<input type="radio" name="galleryType" id="(\w+)"[^>]*>/g)];
assert.deepEqual(radios.map(m=>m[1]),['showPhotos','showVideos','showBoth']);
assert.deepEqual(radios.filter(m=>/\bchecked\b/.test(m[0])).map(m=>m[1]),['showBoth']);
const read = name => fs.readFileSync(path.join(__dirname, '../src', name+'.js'), 'utf8');
const atlas = read('atlas'), detail = read('detail');
const source = [
  read('home'), read('view'), read('import').split('async function readTracks')[0], read('light'),
  atlas.split('function sample(')[0],
  atlas.slice(atlas.indexOf('let indexedSource'),atlas.indexOf('function changeScene(')),
  atlas.slice(atlas.indexOf('function cards()'),atlas.indexOf("$('searchNav').onclick")),
  detail.split('function visitDate(')[0],
  detail.slice(detail.indexOf("window.addEventListener('hashchange'"),detail.indexOf("window.addEventListener('resize'")),
  `const icon=()=>'',glyph={camera:''},allowBasemaps=false,cancelAnimationFrame=()=>{};
  function pan(panel,allowed,move){panel.drag=move}
  function requestAnimationFrame(draw){draw()}
  const lead=()=>'',tripHighlights=()=>'';
  let trip=groupTrip(fromFeed(raw)),data=[trip],searching=false,selected=-1;
  return {cards,makeMap,drawMapPhotos,choose,album,photo,viewer,trip,safeSource,openTrip,openLinkedPhoto,selection:()=>selected};`
].join('\n');
const url = n => 'https://d1sv1htalr3poi.cloudfront.net/photos/v1/'+String(n).repeat(64)+'.jpg';
const raw = {id:'family-visit-example',title:'Island',date:'2025-06-15',kind:'Hiking',region:'West',
  tracks:[[[42,9,20,null],[42.02,9.01,40,null]]],cover:url(3),media:[
    {src:url(1),thumb:url(2),at:.5,routeIndex:0,title:'Harbor',caption:'Lunch <here>',
     activityTitle:'The harbor & back',lat:42.010001,lon:9.005,time:1749988800000},
    {src:url(4),thumb:url(5),poster:url(3),at:null,routeIndex:0,title:'At the lookout'}
  ]};
for(const width of [390, 1250]){
  const elements = {};
  const make = () => ({classList:{add(){},toggle(){}},style:{},children:[],clientWidth:width,focus(){},
    clientHeight:500,setAttribute(k,v){this[k]=v},addEventListener(name,fn){this[name]=fn},querySelector(selector){
      if(selector!=='.mapStrip')return null;
      const buttons=[...this.innerHTML.matchAll(/<button type="button" data-(leg|index)="(\d+)"/g)]
        .map(([,key,value])=>({dataset:{[key]:value}}));
      const rail={clientWidth:width-210,scrollWidth:buttons.length*60,scrollLeft:0,
        scrollBy({left}){this.scrollLeft+=left;this.onscroll()},querySelectorAll:()=>buttons};
      this.strip={children:[make(),rail,make()],buttons};
      return this.strip
    },querySelectorAll(){return []},
    append(child){this.children.push(child)},replaceChildren(){this.children=[];this.innerHTML=''},
    showModal(){this.open=true},close(){if(this.open){this.open=false;this.onclose?.()}},
    click(){this.onclick()},scrollIntoView(){this.scrolled=true}});
  const $ = id => elements[id] ??= make();
  let tiles=[];
  const document = {createElement:make,querySelector:()=>null,querySelectorAll(selector){
    if(selector!=='#album .foto')return [];
    tiles=Array.from($('album').innerHTML.matchAll(/class="foto" data-index="(\d+)"/g),
      ([,index])=>({...make(),dataset:{index}}));
    return tiles
  }};
  // Model the mutually exclusive checked state of the three native radios.
  let checked;
  for(const [,id] of radios){
    Object.defineProperty($(id),'checked',{get:()=>checked===id,set:yes=>{if(yes)checked=id}})
  }
  const select=id=>{$(id).checked=true;$('mediaFilter').onchange()};
  const visible=()=>tiles.filter(b=>!b.hidden).map(b=>+b.dataset.index);
  const page='#adventure/island',location={hash:page};
  const viewport={scrollY:0,scrollTo({top}){this.scrollY=top},addEventListener(name,fn){this[name]=fn}};
  const entries=[{hash:page,state:{saved:true}}];
  let index=0;
  const history={
    get state(){return entries[index].state},
    pushState(state,_,hash){entries.splice(++index,Infinity,{hash,state:structuredClone(state)});location.hash=hash},
    replaceState(state,_,hash){entries[index]={hash,state:structuredClone(state)};location.hash=hash},
    traverse(step){
      const previous=location.hash;
      index+=step;
      location.hash=entries[index].hash;
      viewport.hashchange({oldURL:'file:///index.html'+previous})
    },
    back(){this.traverse(-1)},forward(){this.traverse(1)}
  };
  const build=raw=>new Function('document','$','location','history','window','raw',source)(document,$,location,history,viewport,raw);
  const api=build(raw);
  for(const bad of ['https://other.example/photos/v1/a.jpg',url(2)+'?secret',url(2).replace('https','http'),
                    url(2).replace('/v1/', '/v1/../'),url(2).replace('.net/','.net.example/')]){
    assert.equal(api.safeSource(bad),'');
  }
  api.cards();
  assert.ok($('cards').children[0].innerHTML.includes(url(3)));
  api.makeMap();
  const pins=$('routePhotos'),toggle=$('toggleRoutePhotos');
  assert.equal(pins.innerHTML.match(/class="geoPhoto"/g).length,1);
  assert.ok(pins.innerHTML.includes(url(2)));
  assert.ok(!pins.innerHTML.includes(url(5)));
  assert.equal(toggle['aria-checked'],'true');
  api.album();
  assert.equal($('mediaFilter').hidden,true);
  assert.equal($('albumTotal').textContent,'2 photos');
  const geometry=$('geoLayer').innerHTML,gallery=$('album').innerHTML;
  toggle.onclick();
  assert.equal(toggle['aria-checked'],'false');
  assert.equal(pins.hidden,true);
  assert.equal($('geoLayer').innerHTML,geometry);
  assert.equal($('album').innerHTML,gallery);
  api.makeMap();
  assert.equal(pins.hidden,true);
  api.choose(0,0);
  assert.equal(pins.hidden,false);
  assert.match(pins.innerHTML,/aria-current="true"/);
  for(const id of [2,5])assert.ok($('album').innerHTML.includes(url(id)));
  for(const id of [1,4])assert.ok(!$('album').innerHTML.includes(url(id)));
  api.photo(api.trip,0);
  assert.equal(location.hash,page+'/photo/1');
  assert.equal(history.state.saved,true);
  assert.ok($('big').innerHTML.includes(url(1)));
  assert.match($('caption').innerHTML,/Lunch &#60;here&#62;/);
  assert.match($('caption').innerHTML,/The harbor &#38; back/);
  assert.match($('caption').innerHTML,/2025/);
  assert.equal($('caption').children.at(-2).href,'https://www.google.com/maps/search/?api=1&query=42.010001%2C9.005');
  assert.equal($('caption').children.at(-1).textContent,'Show on map');
  $('caption').children=[];
  $('forward').onclick();
  assert.equal(location.hash,page+'/photo/2');
  assert.equal(entries.length,2);
  assert.ok($('big').innerHTML.includes(url(4)));
  assert.equal($('caption').children.length,1);
  assert.equal($('caption').children.at(-1).textContent,'See route');
  const light=$('light');
  light.onkeydown({key:'ArrowLeft'});
  assert.equal(location.hash,page+'/photo/1');
  $('big').touchstart({target:{tagName:'IMG'},touches:[{clientX:180,clientY:70}]});
  $('big').touchend({changedTouches:[{clientX:80,clientY:73}]});
  assert.equal(location.hash,page+'/photo/2');
  assert.equal(entries.length,2);
  const click=(target,start=target)=>{light.onpointerdown({target:start});light.onclick({target})};
  for(const target of [{tagName:'IMG'},$('caption'),$('forward'),$('back')])click(target);
  click(light,{tagName:'IMG'}); // A drag that started inside is not a backdrop click.
  assert.equal(light.open,true);
  click(light);
  assert.equal(light.open,false);
  assert.equal(location.hash,page);
  assert.deepEqual(history.state,{saved:true});
  history.forward();
  assert.equal(light.open,true);
  assert.ok($('big').innerHTML.includes(url(4)));
  history.back();
  assert.equal(light.open,false);
  history.forward();
  click($('big'));
  assert.equal(light.open,false);
  assert.equal(location.hash,page);
  // A fresh tab has no parent history entry. Closing stays on the same adventure.
  const hosted={media:[],albumPhotos:[raw.media[0],{...raw.media[0],title:'Another caption'}]};
  location.hash=page+'/photo/2';
  api.openLinkedPhoto(hosted);
  assert.match($('caption').innerHTML,/Another caption/);
  light.close();
  assert.equal(location.hash,page);
  for(const bad of ['0','3','-1','1e0','abc']){
    location.hash=page+'/photo/'+bad;
    api.openLinkedPhoto(hosted);
    assert.equal(location.hash,page);
    assert.equal(light.open,false);
  }
  api.viewer(api.trip);
  assert.equal($('plot').innerHTML.match(/class="stop"/g).length,1);
  assert.ok($('moments').innerHTML.includes(url(2)));
  assert.ok($('moments').children[0].innerHTML.includes(url(5)));
  assert.ok($('frame').innerHTML.includes(url(1)));
  assert.equal($('desc').hidden,false);
  assert.equal($('desc').textContent,'Lunch <here>');
  const multi=build({...raw,
    routeNames:['Café & Pier','Café & Pier'],
    tracks:[...raw.tracks,[[42.02,9.01],[42.04,9.02]]],
    media:[{...raw.media[0],at:.25},{...raw.media[1],routeIndex:1}]});
  multi.openTrip(multi.trip);
  assert.equal(location.hash,'#adventure/island');
  assert.equal(toggle.hidden,false);
  assert.equal(toggle['aria-checked'],'false');
  assert.equal(pins.innerHTML,'');
  toggle.onclick();
  assert.ok(pins.innerHTML.includes(url(2)));
  assert.ok(!pins.innerHTML.includes(url(5)));
  viewport.scrollY=560;
  $('legList').scrollTop=180;
  $('routePlus').click();
  $('mapPanel').drag(40,-15);
  const overview=$('geoLayer').innerHTML;
  multi.choose(1);
  const copied=location.hash;
  assert.equal(copied,'#where_we_went/island/cafe_and_pier_2');
  assert.equal(index,1);
  multi.choose(1);
  assert.equal(index,1,'Selecting the same route should not add a step');
  viewport.scrollY=610;
  $('legList').scrollTop=200;
  multi.choose(0);
  assert.equal(index,2);
  viewport.scrollY=900;
  $('legList').scrollTop=0;
  history.back();
  assert.equal(location.hash,copied);
  assert.equal(multi.selection(),1);
  assert.deepEqual([viewport.scrollY,$('legList').scrollTop],[610,200]);
  history.back();
  assert.equal(location.hash,page);
  assert.equal(history.state.saved,true);
  assert.equal(multi.selection(),-1);
  assert.deepEqual(visible(),[0,1]);
  assert.equal($('geoLayer').innerHTML,overview);
  assert.deepEqual([viewport.scrollY,$('legList').scrollTop],[560,180]);
  history.forward();
  assert.equal(location.hash,copied);
  assert.equal(multi.selection(),1);
  assert.deepEqual(visible(),[1]);
  assert.equal(entries.length,3);
  assert.equal(toggle.hidden,false);
  assert.match(pins.innerHTML,/aria-label="Route photos"/);
  assert.ok(pins.innerHTML.includes(url(5)));
  assert.doesNotMatch(pins.innerHTML,/geoPhoto|<circle/);
  pins.strip.buttons[0].onclick();
  assert.ok($('big').innerHTML.includes(url(4)));
  assert.equal(location.hash,copied+'/photo/2');
  multi.openTrip(multi.trip);
  assert.equal(multi.selection(),1);
  assert.equal(location.hash,copied+'/photo/2');
  multi.openLinkedPhoto(multi.trip);
  assert.ok($('big').innerHTML.includes(url(4)));
  light.close();
  assert.equal(location.hash,copied);
  history.back();
  assert.equal(location.hash,page);
  assert.equal(multi.selection(),-1);
  history.forward();
  assert.equal(location.hash,copied);
  assert.equal(multi.selection(),1);
  multi.choose(0);
  assert.equal(location.hash,'#where_we_went/island/cafe_and_pier');
  location.hash=copied;
  multi.openTrip(multi.trip);
  assert.equal(multi.selection(),1);
  multi.choose(0);
  assert.equal(toggle['aria-checked'],'true');
  toggle.onclick();
  multi.choose(-1);
  assert.equal(location.hash,'#where_we_went/island');
  assert.equal(toggle['aria-checked'],'false');
  multi.photo(multi.trip,0);
  // The native dialog's close event arrives after the map button handler.
  const onclose=light.onclose;
  light.onclose=null;
  $('caption').children.at(-1).click();
  light.onclose=onclose;
  light.onclose();
  assert.equal(location.hash,'#where_we_went/island/cafe_and_pier');
  assert.equal(multi.selection(),0);
  assert.equal(toggle['aria-checked'],'true');
  assert.ok($('mapPanel').scrolled);
  toggle.onclick();
  multi.choose(-1);
  const place={placeOnly:true,media:[],albumPhotos:[{...raw.media[0],at:null},raw.media[1]]};
  multi.drawMapPhotos(place,()=>[width/2,250],width,500,[]);
  $('toggleAreaPhotos').onclick();
  assert.ok($('areaPhotos').innerHTML.includes(url(2)));
  assert.ok(!$('areaPhotos').innerHTML.includes(url(5)));
  const noGps={...place,albumPhotos:[raw.media[1]]};
  multi.drawMapPhotos(noGps,()=>[width/2,250],width,500,[]);
  assert.match($('areaPhotos').innerHTML,/aria-label="Trip photos"/);
  $('areaPhotos').strip.buttons[0].onclick();
  assert.ok($('big').innerHTML.includes(url(4)));
  light.close();
  multi.drawMapPhotos(place,()=>[-10,-10],width,500,[]);
  assert.equal($('toggleAreaPhotos').hidden,true);
  assert.equal($('areaPhotos').innerHTML,'');

  // A known outing with no timed points still has photos, but no fabricated pins.
  const untimed=build({...raw,
    tracks:Array(14).fill(raw.tracks[0]),media:[
      ...Array.from({length:14},(_,routeIndex)=>({...raw.media[1],routeIndex})).filter(m=>m.routeIndex!==8),
      {routeIndex:1,src:'media/test.mp4',video:true,title:'Clip'}
    ]});
  untimed.choose(-1);
  assert.equal(toggle.hidden,false);
  assert.equal(toggle['aria-checked'],'false');
  toggle.onclick();
  assert.match(pins.innerHTML,/aria-label="Photos by route"/);
  assert.doesNotMatch(pins.innerHTML,/geoPhoto|<circle|data-leg="8"/);
  const strip=pins.strip;
  assert.equal(strip.buttons.length,13);
  assert.equal(strip.buttons.at(-1).dataset.leg,'13');
  const [prev,rail,next]=strip.children;
  assert.equal(next.hidden,width>1000);
  if(!next.hidden){
    assert.equal(prev.disabled,true);
    next.onclick();
    assert.equal(prev.disabled,false);
    assert.ok(rail.scrollLeft>0)
  }
  untimed.makeMap();
  assert.equal(pins.strip,strip);
  strip.buttons[1].onclick();
  assert.equal(untimed.selection(),1);
  assert.equal(pins.strip.buttons.length,2);
  pins.strip.buttons[1].onclick();
  assert.match($('big').innerHTML,/video controls.*media\/test.mp4/);
  assert.equal(location.hash,'#where_we_went/island/video/1');
  $('forward').onclick();
  assert.equal(location.hash,'#where_we_went/island/photo/1');
  assert.ok(untimed.trip.media.every(m=>m.at===null));
  toggle.onclick();
  untimed.choose(8);
  assert.equal(toggle.hidden,true);
  assert.equal(pins.innerHTML,'');
  untimed.choose(-1);
  assert.equal(toggle.hidden,false);
  assert.equal(toggle['aria-checked'],'false');
  light.close();

  // The filter changes just the gallery and its viewer, keeping album URLs intact.
  history.replaceState({},'',page);
  const mixed=build({...raw,tracks:Array(3).fill(raw.tracks[0]),media:[
    {src:'media/one.mp4',routeIndex:0,title:'Clip one'},
    {...raw.media[1],routeIndex:0},
    {src:'media/two.mp4',routeIndex:1,title:'Clip two'},
    {...raw.media[1],routeIndex:1},
    {src:'media/three.mp4',routeIndex:2,title:'Clip three'}
  ]});
  mixed.openTrip(mixed.trip);
  assert.equal($('mediaFilter').hidden,false);
  assert.equal(checked,'showBoth');
  assert.equal($('photoCount').textContent,2);
  assert.equal($('videoCount').textContent,3);
  assert.equal($('album').innerHTML.match(/class="videoBadge"/g).length,3);
  assert.deepEqual(visible(),[0,1,2,3,4]);
  const originalTiles=tiles,originalMap=$('geoLayer').innerHTML;
  select('showPhotos');
  assert.deepEqual(visible(),[1,3]);
  assert.equal($('albumTotal').textContent,'2 photos');
  tiles[3].click();
  assert.equal(location.hash,page+'/photo/2');
  $('forward').click();
  assert.equal(location.hash,page+'/photo/1');
  light.close();
  select('showVideos');
  assert.deepEqual(visible(),[0,2,4]);
  assert.equal($('albumTotal').textContent,'3 videos');
  assert.equal(tiles,originalTiles);
  assert.equal($('geoLayer').innerHTML,originalMap);
  tiles[2].click();
  assert.equal(location.hash,page+'/video/2');
  assert.match($('caption').innerHTML,/2 of 3/);
  history.back();
  history.forward();
  $('forward').click();
  assert.equal(location.hash,page+'/video/3');
  $('forward').click();
  assert.equal(location.hash,page+'/video/1');
  light.close();
  mixed.choose(1);
  assert.deepEqual(visible(),[2]);
  assert.equal($('albumTotal').textContent,'1 video');
  const route=location.hash;
  tiles[0].click();
  assert.equal(location.hash,route+'/video/2');
  assert.equal($('forward').disabled,true);
  light.close();
  select('showBoth');
  assert.deepEqual(visible(),[2,3]);
  tiles[0].click();
  assert.equal($('forward').disabled,false);
  $('forward').click();
  assert.equal(location.hash,route+'/photo/2');
  light.close();
  select('showPhotos');
  mixed.choose(2);
  assert.equal($('mediaFilter').hidden,true);
  assert.equal($('albumTotal').textContent,'1 video');
  assert.deepEqual(visible(),[4]);
  $('allPics').click();
  assert.deepEqual(visible(),[1,3]);
  mixed.choose(-1);
  mixed.openTrip(mixed.trip);
  assert.equal(checked,'showBoth');
  assert.deepEqual(visible(),[0,1,2,3,4]);

  // A long tour packs the route numbers into a band around the track.
  // The overview should still have clickable photos across the whole journey.
  const tracks=Array.from({length:84},(_,i)=>[[38,20-i*.5],[38,19.5-i*.5]]);
  const tour=build({...raw,tracks,media:tracks.map((_,i)=>({
    src:'media/stop-'+i+'.jpg',routeIndex:i,lat:38,lon:19.75-i*.5
  }))});
  const mapButtons=[];
  pins.querySelectorAll=selector=>{
    assert.equal(selector,'.geoPhoto');
    mapButtons.push(...Array.from(pins.innerHTML.matchAll(/class="geoPhoto" data-index="(\d+)"/g),
      ([,index])=>({...make(),dataset:{index}})));
    return mapButtons
  };
  history.replaceState({},'',page);
  tour.openTrip(tour.trip);
  assert.equal(toggle['aria-checked'],'false');
  toggle.click();
  assert.equal(mapButtons.length,width<510?3:6);
  assert.equal(new Set(mapButtons.map(b=>b.dataset.index)).size,mapButtons.length);
  assert.equal(mapButtons[0].dataset.index,'0');
  const last=mapButtons.find(b=>b.dataset.index==='83');
  assert.ok(last);
  const connectors=$('routePhotoLines');
  assert.equal(connectors.innerHTML.match(/<circle /g).length,mapButtons.length);
  last.click();
  assert.equal(location.hash,page+'/photo/84');
  assert.match($('big').innerHTML,/media\/stop-83\.jpg/);
  light.close();
  toggle.click();
  assert.equal(pins.hidden,true);
  assert.equal(connectors.style.display,'none');
  toggle.click();
  assert.equal(pins.hidden,false);
  assert.equal(connectors.style.display,'');
  console.log('Photo UI logic passed for '+width+'px. Cover, gallery, route pin, replay and viewer checked.');
}

// Exercise the private form independently of the public gallery. The downloaded
// selection must never copy source names, activity details, or unselected rows.
{
  const html=fs.readFileSync(path.join(__dirname,'../src/photo_review.html'),'utf8');
  const script=html.split('<script>')[1].split('</script>')[0];
  const plan={album:'family-visit-example',title:'Island',counts:{gallery_only:1,bytes:2000},
    suggested:'a',issues:[],photos:['a','b'].map(sha=>({sha,title:'Example',at:null,
      variants:{thumb:'t',src:'s',cover:'c'},fingerprint:'f',files:['private.jpg']}))};
  function make(){
    const fields={};
    return {append(){},querySelector:k=>fields[k]??=make(),querySelectorAll:()=>[{},{},{}]};
  }
  const doc=make();
  doc.querySelector('template').content={firstElementChild:{cloneNode:make}};
  const api=new Function('document','data',script.replace('/* REVIEW_DATA */null','data')+
    '\nreturn {cards,selection}')(doc,plan);
  const [first,second]=api.cards;
  assert.deepEqual(api.selection().photos,[]);
  assert.equal(doc.querySelector('button').disabled,true);
  second.pick.checked=true;second.pick.onchange();
  second.caption.value='  Lunch by the bay  ';
  assert.equal(doc.querySelector('button').disabled,false);
  const selection=api.selection();
  assert.equal(selection.cover,'b');
  assert.deepEqual(selection.photos,[{sha:'b',title:'Lunch by the bay',variants:plan.photos[1].variants,fingerprint:'f'}]);
  first.include.checked=true;first.include.onchange();
  second.include.checked=false;second.include.onchange();
  assert.equal(api.selection().cover,'');
  assert.equal(doc.querySelector('button').disabled,true);
  console.log('Private form requires selection and a cover. Captions and approved rows only.');
}

// Run the hosted path of the bundled loader with no access to local album files.
async function checkHostedImages(){
  const loader=read('local').split('useLocalAlbums().finally(')[0];
  const code=read('import').slice(read('import').indexOf('function safeSource('),read('import').indexOf('function fromFeed('));
  const card={id:'family-visit-example'};
  const key=n=>String(n).repeat(64);
  const feed={base:'https://d1sv1htalr3poi.cloudfront.net/photos/v1/',about:[key(4),key(5),key(6)],cards:{
    [card.id]:{cover:key(1),pictures:[
      {thumb:key(2),src:key(3),caption:'The pier',activityTitle:'Coastal ride',lat:0,lon:3},
      {thumb:key(2),src:key(3),caption:'',activityTitle:'A day at sea'},
      {thumb:key(7),src:key(8),caption:'The waves',activityTitle:'A day at sea',video:true}]}
  }};
  const panel={aboutPhotos:{hidden:true,children:[{},{},{}]},aboutPic:{hidden:true},
    about:{showModal(){this.open=true}},photoFeed:{textContent:JSON.stringify(feed)}};
  const $=id=>panel[id];
  const show=atlas.slice(atlas.indexOf('function showAbout()'),atlas.indexOf("$('bio').onclick"));
  const api=new Function('location','$','tripIndex','data',code+'\n'+loader+'\n'+show+
    '\nlet aboutSources=[];const heroSrc=t=>t.cover;return {useLocalAlbums,showAbout}')({protocol:'https:'},$,()=>[card],[card]);
  await api.useLocalAlbums();
  assert.ok(panel.aboutPhotos.children.every(img=>!img.src));
  api.showAbout();
  assert.ok(panel.about.open&&!panel.aboutPhotos.hidden&&panel.aboutPic.hidden);
  assert.deepEqual(panel.aboutPhotos.children.map(img=>img.src),[url(4),url(5),url(6)]);
  panel.aboutPhotos.children[1].onerror();
  assert.ok(panel.aboutPhotos.hidden&&!panel.aboutPic.hidden);
  assert.equal(panel.aboutPic.src,url(1));
  api.showAbout();
  assert.ok(!panel.aboutPhotos.hidden&&panel.aboutPic.hidden);
  assert.equal(card.cover,url(1));
  assert.equal(card.albumPhotos.length,3);
  assert.equal(card.albumPhotos[2].src,url(8).replace('.jpg','.mp4'));
  assert.equal(card.albumPhotos[2].thumb,url(7));
  assert.equal(card.albumPhotos[2].video,true);
  assert.equal(card.albumPhotos[0].src,url(3));
  assert.equal(card.albumPhotos[0].thumb,url(2));
  assert.deepEqual(card.albumPhotos.map(m=>m.title),['The pier','A day at sea','The waves']);
  assert.equal(card.albumPhotos[0].activityTitle,'Coastal ride');
  assert.equal(card.albumPhotos[0].lat,0);
  assert.equal(card.albumPhotos[1].lat,undefined);
  assert.ok(card.albumPhotos.every(m=>m.at===null));
  console.log('Hosted loader preserved the selected cover and repeated image placements without private files.');
}
checkHostedImages().catch(error=>{console.error(error);process.exitCode=1});

// Standalone album timeline with simulated mobile and desktop positions.
for(const width of [390,1250]){
  const elements={},desktop=width>800;
  let focused,scrolled;
  const entries=[{hash:'',state:null}];
  let index=0;
  const location={
    get hash(){return entries[index].hash},
    set hash(value){
      const hash='#'+value.replace(/^#/,'');
      if(hash===this.hash)return;
      entries.splice(++index,Infinity,{hash,state:null})
    }
  };
  const history={
    get state(){return entries[index].state},
    pushState(state,_,hash){entries.splice(++index,Infinity,{hash,state:structuredClone(state)})},
    replaceState(state,_,hash){entries[index]={hash,state:structuredClone(state)}},
    back(){index--;api.navigate()},forward(){index++;api.navigate()}
  };
  const window={innerHeight:800,innerWidth:width,scrollY:0,scrollBy({top}){this.scrollY+=top},scrollTo({top}){this.scrollY=top}};
  const make=()=>({
    children:[],classList:{toggle(){},remove(){},add(){}},attrs:{},isConnected:true,
    offsetHeight:48,offsetWidth:68,offsetLeft:0,offsetTop:0,scrollTop:0,
    append(child){this.children.push(child)},replaceChildren(){this.children=[]},
    get firstElementChild(){return this.children[0]},
    setAttribute(k,v){this.attrs[k]=v},removeAttribute(k){delete this.attrs[k]},
    querySelector(key){return key==='[aria-current]'?this.children.find(b=>b.attrs['aria-current']):make()},
    querySelectorAll(){return []},
    getBoundingClientRect(){return {top:(this.y||0)-window.scrollY}},
    scrollIntoView(){scrolled=this;window.scrollY=this.y},scrollTo(p){this.last=p},
    click(){this.onclick()},focus(){focused=this},setPointerCapture(){}
  });
  const $=id=>elements[id]??=make(),document={createElement:make,documentElement:{scrollHeight:13000}};
  const trips=Array.from({length:11},(_,i)=>({date:(2016+i)+'-06-12',title:'Island '+i,placeOnly:true}));
  trips.push({date:'2016-03-05',lastDay:'2026-07-19',placeOnly:true,title:'Seasons'},
             {date:'',placeOnly:true,title:'Undated'});
  for(const [i,t] of trips.entries()){
    t.id='island-'+i;t.routes=[];t.albumPhotos=[];t.media=[];
    t.region='West'
  }
  const api=new Function('$','document','window','location','history','data','matchMedia',[
    read('home'),read('view').split('function replayProjection')[0],
    atlas.split('function sample(')[0],
    atlas.slice(atlas.indexOf('function cards()'),atlas.indexOf("$('searchNav').onclick")),
    detail.slice(detail.indexOf('function navigate('),detail.indexOf("window.addEventListener('hashchange'")),
    atlas.slice(atlas.indexOf('let indexedSource'),atlas.indexOf('function changeScene(')),
    read('places'),
    'const feature=()=>{},icon=()=>"";',
    'let searching=false,wide=false,trip,current=0,selected,focusPhoto,filterPhotos;',
    'return {cards,followYear,navigate,search(q){searching=true;$("find").value=q;cards()}}'
  ].join('\n'))($,{...document,querySelectorAll:()=>[]},window,location,history,trips,q=>({matches:desktop&&q.includes('min-width')}));
  api.cards();
  const rail=$('years'),groups=$('cards').children;
  rail.clientWidth=desktop?104:width;rail.clientHeight=desktop?550:68;
  assert.equal(rail.children.length,11);
  assert.deepEqual(groups.map(g=>g.children.length),[2,...Array(11).fill(1)]);
  assert.equal(groups.at(-1).attrs['aria-label'],'Undated adventures');
  groups.forEach((g,i)=>{g.y=500+i*1000;g.firstElementChild.y=g.y});
  rail.children.forEach((b,i)=>{b.offsetLeft=desktop?0:i*68;b.offsetTop=desktop?i*48:0});
  assert.equal(rail.children[8].href,'#adventures/2018');
  rail.children[8].onclick({metaKey:true,preventDefault(){assert.fail('Allow opening a new tab')}});
  assert.equal(location.hash,'');
  rail.onpointerdown({currentTarget:rail,target:rail.children[0],button:0,pointerId:1,pointerType:desktop?'mouse':'touch'});
  if(desktop){
    rail.onpointermove({pointerId:1,buttons:1,clientY:310});
    rail.onpointermove({pointerId:1,buttons:1,clientY:390});
    rail.onpointerup();
  }else{
    assert.ok(!rail.onpointermove);
    rail.children[8].click();
    assert.ok(rail.last.left>0);
  }
  assert.equal(scrolled,groups[8]);
  assert.equal(focused,groups[8].firstElementChild);
  assert.equal(rail.querySelector('[aria-current]').textContent,'2018');
  assert.equal(location.hash,'#adventures/2018');
  assert.equal(index,1);
  rail.children[2].click();
  assert.equal(location.hash,'#adventures/2024');
  history.back();
  assert.equal(scrolled,groups[8]);
  history.forward();
  assert.equal(scrolled,groups[2]);
  rail.children[8].click();
  window.scrollY=0;
  api.navigate(false);
  assert.equal(window.scrollY,groups[8].y);
  window.scrollY=groups[5].y-140;
  api.followYear({type:'scroll'});
  assert.equal(rail.querySelector('[aria-current]').textContent,'2021');
  const card=groups[5].firstElementChild;
  card.click();
  assert.equal(location.hash,'#adventure/island_5');
  api.navigate();
  assert.match($('returnVisits').innerHTML,/href="#adventures\/2021".*All adventures/);
  assert.equal(window.scrollY,0);
  history.back();
  assert.equal(location.hash,'#adventures/2021');
  assert.equal(focused,card);
  assert.equal(card.getBoundingClientRect().top,140);
  history.forward();
  history.back();
  assert.equal(card.getBoundingClientRect().top,140);
  window.scrollY=groups[8].y+24;
  const older=groups[8].firstElementChild;
  older.click();api.navigate();
  location.hash='#trips/2018';api.navigate();
  assert.equal(location.hash,'#adventures/2018');
  assert.equal(focused,older);
  assert.equal(older.getBoundingClientRect().top,-24);
  assert.equal(rail.querySelector('[aria-current]').textContent,'2018');
  api.search('Island 7');
  const match=$('cards').firstElementChild;
  match.y=500;window.scrollY=360;
  match.click();api.navigate();
  api.cards();
  history.back();
  assert.equal($('find').value,'Island 7');
  assert.equal(focused,$('cards').firstElementChild);
  assert.notEqual(focused,match);
  console.log('Year navigation, repeated Back/Forward, return links and rebuilt results passed for '+width+'px.');
}
