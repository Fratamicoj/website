// Only the Mac preview server turns this flag on in its in-memory copy.
// Public pages never request private album data.
async function useLocalAlbums(){
 const preview=/* MAC_PREVIEW */false;
 const featuredStories=/* FEATURES */{};
 const galleries=JSON.parse($('photoFeed')?.textContent||'[]');
 const hasPhotos=!!galleries.cards;
 const webPhoto=(key,video=false)=>typeof key==='string'&&/^[0-9a-f]{64}$/.test(key)
  ?safeSource(galleries.base+key+(video===true?'.mp4':'.jpg')):'';
 if(galleries.about)aboutSources=galleries.about.map(webPhoto);
 else if(preview||location.protocol==='file:')aboutSources=['sydney','cliffs','lakeside'].map(name=>'data/about/'+name+'.jpg');
 function hosted(){
  if(!hasPhotos)return;
  for(const group of tripIndex()){
   for(const t of group.returns||[group]){
    const gallery=galleries.cards[t.id];
    if(!gallery)continue;
    t.featuredStory=featuredStories[t.title];
    t.cover=webPhoto(gallery.cover);
    t.albumPhotos=gallery.pictures.map((m,i)=>({
     ...photoText(m,i),thumb:webPhoto(m.thumb),src:webPhoto(m.src,m.video),video:!!m.video,lat:m.lat,lon:m.lon,at:null
    }))
   }
   if(group.returns)group.cover=group.returns.find(t=>t.cover)?.cover||''
  }
 }
 const online=location.protocol!=='file:'&&!preview;
 const edition=online&&hasPhotos&&JSON.parse($('albumFeed')?.textContent||'null');
 if(online&&(!edition||edition.checksum!==galleries.checksum)){hosted();return}
 function read(src,kind,signal){
  return new Promise((resolve,reject)=>{
   const el=document.createElement('script');
   function release(){
    signal?.removeEventListener('abort',abort);el.remove();el.onload=el.onerror=null
   }
   function abort(){release();reject(new Error('Album closed'))}
   el.onload=()=>{release();resolve(el[kind])};
   el.onerror=()=>{release();reject(new Error('Local file unavailable'))};
   signal?.addEventListener('abort',abort,{once:true});
   el.src=src;document.head.append(el)
  })
 }
 const library=online?edition:await read('data/development/library.js','library').catch(()=>null);
 if(!library?.feed?.length||(!online&&!(library.expires>Date.now()))){hosted();return}
 const links=!online&&hasPhotos?await read('data/development/photo-links.js','photos').catch(()=>null):null;
 const assets=links?.checksum===galleries.checksum?links?.images:null;
 const sizes=src=>assets?.[src?.split('/').pop().split('.')[0]];
 function cover(entry){
  if(entry?.cover)entry.cover=online?webPhoto(entry.cover):webPhoto(sizes(entry.cover)?.cover)||entry.cover
 }
 for(const t of library.feed){
  cover(t);
  const feature=featuredStories[t.title];
  const cached=feature&&t.summary.stories.find(s=>s.key===feature.key);
  if(cached&&!cached.milestones)Object.assign(cached,feature);
  for(const part of [...t.summary.parts,...t.summary.stories,t.summary.ride])cover(part)
 }
 const raw=library.feed;
 const full=raw.map(fromFeed);
 // Retain the published routes so a copied map link still selects the exact
 // dated visit when the Mac loads a more comprehensive local collection.
 publishedMaps=albumLinks();
 globalThis.readLocalAlbum=async(id,signal)=>{
  const src=library.albums[id];
  if(online){
   if(typeof src!=='string'||!/^([a-f0-9]{64})$/.test(src))throw new Error('Unknown album');
   const response=await fetch('public-albums/'+src+'.json',{signal,redirect:'error'});
   if(!response.ok)throw new Error('Album unavailable');
   const entry=await response.json();
   cover(entry);
   for(const m of entry.media){
    m.thumb=webPhoto(m.thumb);
    m.src=webPhoto(m.src,m.video);
    if(m.poster)m.poster=webPhoto(m.poster)
   }
   return entry
  }
  if(Date.now()>=library.expires||!/^data\/development\/albums\/[a-f0-9]{64}\.js$/.test(src))
   throw new Error('Album unavailable');
  const entry=await read(src,'album',signal);
  for(const m of entry.media){
   if(m.video)continue;
   const versions=sizes(m.src);
   if(versions){
    if(entry.cover===m.src)m.poster=webPhoto(versions.cover);
    m.thumb=webPhoto(versions.thumb);
    m.src=webPhoto(versions.src)||m.src
   }
  }
  cover(entry);
  return entry
 };
 data=full;
 $('tripFeed').textContent=JSON.stringify(raw);
 $('routeFile').hidden=true;
 const style=document.createElement('style');
 style.textContent=/* LOCAL_STYLES */'';
 document.head.append(style);
 /* LOCAL_BROWSER */
}
useLocalAlbums().finally(()=>{
 cards();
 navigate(location.hash==='#adventures'||location.hash==='#trips');
});
