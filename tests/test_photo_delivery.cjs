// Validate the generated HTML locally. --live also compares the published
// page and downloads representative images from the fixed CloudFront host.
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const html=fs.readFileSync(process.argv[2]||'index.html','utf8');
const marker='<script id="photoFeed" type="application/json">';
const feed=JSON.parse(html.split(marker)[1].split('</script>')[0]);
const base='https://d1sv1htalr3poi.cloudfront.net/photos/v1/';
assert.equal(feed.base,base,'Use the verified photo build. A maps-only page cannot pass this check.');
const cards=Object.keys(feed.cards).map(id=>({id}));
assert.ok(cards.length>0);
const extract=(start,end)=>{
 const i=html.indexOf(start),j=html.indexOf(end,i);
 assert.ok(i>=0&&j>i,'Missing bundled gallery code');
 return html.slice(i,j);
};
const loader=extract('function safeSource(','function fromFeed(')+'\n'+
             extract('async function useLocalAlbums()','useLocalAlbums().finally(');
const $=id=>{assert.equal(id,'photoFeed');return {textContent:JSON.stringify(feed)}};
const app=new Function('location','$','tripIndex','let aboutSources=[];\n'+loader+'\nreturn async()=>{await useLocalAlbums();return aboutSources};')(
 {protocol:'https:'},$,()=>cards);
const url=hash=>{
 assert.match(hash,/^[a-f0-9]{64}$/);
 return base+hash+'.jpg'
};
async function download(url){
 const res=await fetch(url,{redirect:'error',signal:AbortSignal.timeout(60000)});
 assert.equal(res.status,200);
 return res
}
async function verify(){
 const about=await app();
 assert.deepEqual(about||[],(feed.about||[]).map(url));
 let count=0;
 for(const card of cards){
  const album=feed.cards[card.id];
  assert.equal(card.cover,url(album.cover));
  assert.equal(card.albumPhotos.length,album.pictures.length);
  card.albumPhotos.forEach((m,i)=>{
   const row=album.pictures[i];
   assert.equal(m.thumb,url(row.thumb));
   assert.equal(m.src,url(row.src));
   for(const field of ['caption','activityTitle','lat','lon'])assert.ok(m[field]===row[field],field+' changed');
   count++;
  })
 }
 console.log('Hosted loader verified',cards.length,'covers,',count,'photo placements, and',(feed.about||[]).length,'About us images.');
 if(!process.argv.includes('--live'))return;
 const page=await download('https://fratamicoadventures.com/');
 assert.ok(await page.text()===html,'The live homepage differs from the local build. Check Pages deployment and caches.');
 const first=cards[0],last=cards.at(-1);
 const sample=new Set([first.cover,first.albumPhotos[0].thumb,first.albumPhotos[0].src,last.cover,
                       last.albumPhotos.at(-1).src,...(about||[])]);
 for(const href of sample){
  const r=await download(href);
  assert.match(r.headers.get('content-type')||'',/^image\/jpeg\b/i);
  const sum=crypto.createHash('sha256').update(Buffer.from(await r.arrayBuffer())).digest('hex');
  assert.equal(href,url(sum),'Unexpected CloudFront image content')
 }
 console.log('Production HTML matched and',sample.size,'live images passed byte checks.')
}
verify().catch(err=>{console.error(err.message);process.exitCode=1});
