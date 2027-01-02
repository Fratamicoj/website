// Validate the generated HTML locally. --live also compares the published
// page and downloads representative images from the fixed CloudFront host.
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const html=fs.readFileSync(process.argv[2]||'index.html','utf8');
const marker='<script id="photoFeed" type="application/json">';
const feed=JSON.parse(html.split(marker)[1].split('</script>')[0]);
const base='https://d1sv1htalr3poi.cloudfront.net/photos/v1/';
assert.equal(feed.base,base,'Use the verified photo build. A maps-only page cannot pass this check.');
const expected=Object.keys(feed.cards);
assert.ok(expected.length>0,'The gallery is empty.');
const extract=(start,end)=>{
 const i=html.indexOf(start),j=html.indexOf(end,i);
 assert.ok(i>=0&&j>i,'Missing bundled gallery code');
 return html.slice(i,j);
};
const loader=extract('function safeSource(','function fromFeed(')+'\n'+
             extract('async function useLocalAlbums()','useLocalAlbums().finally(');
// Use the same visits, pins, and grouped cards the hosted page actually renders.
const $=id=>{
 if(id==='albumFeed')return null; // Exercise the standalone gallery fallback too.
 const tag='<script id="'+id+'" type="application/json">';
 return {textContent:extract(tag,'</script>').slice(tag.length)};
};
const index=extract("let data=JSON.parse($('tripFeed')",'let lastWidth=')+
            extract('let indexedSource','function datedTrips(');
const tripIndex=new Function('$','fromFeed',index+'\nreturn tripIndex')($,raw=>raw);
const app=new Function('location','$','tripIndex','let aboutSources=[];\n'+loader+'\nreturn async()=>{await useLocalAlbums();return aboutSources};')(
 {protocol:'https:'},$,tripIndex);
const url=(hash,video=false)=>{
 assert.match(hash,/^[a-f0-9]{64}$/);
 return base+hash+(video===true?'.mp4':'.jpg')
};
async function download(url){
 const res=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(60000)});
 assert.equal(res.status,200);
 return res
}
async function verify(){
 const about=await app();
 const groups=tripIndex();
 const cards=groups.flatMap(group=>group.returns||[group]).filter(card=>card.albumPhotos);
 assert.deepEqual(cards.map(card=>card.id).sort(),expected.sort(),'Some hosted galleries are unreachable.');
 for(const group of groups){
  if(group.returns?.some(visit=>visit.albumPhotos))assert.ok(group.cover,'Missing return visit cover');
 }
 assert.deepEqual(about||[],(feed.about||[]).map(url));
 let count=0,videos=0,clip;
 for(const card of cards){
  const album=feed.cards[card.id];
  assert.equal(card.cover,url(album.cover));
  assert.equal(card.albumPhotos.length,album.pictures.length);
  card.albumPhotos.forEach((m,i)=>{
   const row=album.pictures[i];
   assert.equal(m.thumb,url(row.thumb));
   assert.equal(m.video,!!row.video);
   assert.equal(m.src,url(row.src,row.video));
   if(m.video){videos++;clip??=m}
   for(const field of ['caption','activityTitle','lat','lon'])assert.ok(m[field]===row[field],field+' changed');
   count++;
  })
 }
 console.log('Hosted loader verified',cards.length,'covers,',count-videos,'photos,',videos,'clips, and',(feed.about||[]).length,'About us images.');
 assert.ok(count>videos,'The published gallery is missing photos.');
 if(process.argv.includes('--videos'))assert.ok(clip,'The published gallery is missing videos.');
 if(!process.argv.includes('--live'))return;
 const page=await download('https://fratamicoadventures.com/');
 assert.ok(await page.text()===html,'The live homepage differs from the local build. Check Pages deployment and caches.');
 const first=cards[0],last=cards.at(-1);
 const sample=new Set([first.cover,first.albumPhotos[0].thumb,first.albumPhotos[0].src,last.cover,
                       last.albumPhotos.at(-1).src,...(about||[])]);
 if(clip){
  sample.add(clip.src);sample.add(clip.thumb);
  const seek=await fetch(clip.src,{headers:{Range:'bytes=0-15'},redirect:'error',signal:AbortSignal.timeout(30000)});
  assert.equal(seek.status,206,'Clip seeking requires byte ranges');
  assert.equal((await seek.arrayBuffer()).byteLength,16)
 }
 for(const href of sample){
  const r=await download(href);
  const video=href.endsWith('.mp4');
  assert.equal(r.headers.get('content-type')?.split(';')[0],video?'video/mp4':'image/jpeg');
  const sum=crypto.createHash('sha256').update(Buffer.from(await r.arrayBuffer())).digest('hex');
  assert.equal(href,url(sum,video),'Unexpected CloudFront media content')
 }
 console.log('Production HTML matched and',sample.size,'live files passed byte checks.')
}
verify().catch(err=>{console.error(err.message);process.exitCode=1});
