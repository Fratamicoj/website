// The public maps-only build must never request the local photo files.
const assert=require('node:assert/strict'),fs=require('node:fs');
const page=fs.readFileSync('index.html','utf8');
const source="let aboutSources=[];"+page.slice(page.indexOf('function safeSource('),page.indexOf('function fromFeed('))+
 page.slice(page.indexOf('async function useLocalAlbums(){')+'async function useLocalAlbums(){'.length,page.indexOf(' function hosted(){'));
const show=page.slice(page.indexOf('function showAbout()'),page.indexOf("$('bio').onclick=showAbout;"));
const setup=new Function('$','location',source+'\n'+show+
  '\nconst data=["cover"],heroSrc=t=>t;return showAbout');
const keys=['a','b','c'].map(c=>c.repeat(64));
const base='https://d1sv1htalr3poi.cloudfront.net/photos/v1/';
function open(protocol,feed){
 const el={about:{showModal(){this.open=true}},aboutPic:{hidden:true},
  aboutPhotos:{hidden:true,children:[{},{},{}]},photoFeed:{textContent:JSON.stringify(feed)}};
 const display=setup(id=>el[id],{protocol});
 assert.ok(el.aboutPhotos.children.every(img=>!img.src));
 display();
 assert.ok(el.about.open);
 return el;
}
for(const feed of [[],{about:keys.slice(1),base},{about:keys,base:'https://example.org/'}]){
 const el=open('https:',feed);
 assert.ok(el.aboutPhotos.hidden&&!el.aboutPic.hidden);
 assert.equal(el.aboutPic.src,'cover');
 assert.ok(el.aboutPhotos.children.every(img=>!img.src));
}
const local=open('file:',[]);
assert.deepEqual(local.aboutPhotos.children.map(img=>img.src),['sydney','cliffs','lakeside'].map(k=>'data/about/'+k+'.jpg'));
const hosted=open('https:',{about:keys,base});
assert.ok(!hosted.aboutPhotos.hidden&&hosted.aboutPic.hidden);
assert.deepEqual(hosted.aboutPhotos.children.map(img=>img.src),keys.map(k=>base+k+'.jpg'));
hosted.aboutPhotos.children[1].onerror();
assert.ok(hosted.aboutPhotos.hidden&&!hosted.aboutPic.hidden);
assert.equal(hosted.aboutPic.src,'cover');
console.log('About us passed local, hosted, missing image and maps-only checks.');
