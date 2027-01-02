// Apply the site's own pin and gallery ordering. Repeated images can have
// different captions, activity titles, and locations. Match each occurrence.
const fs=require('node:fs'),path=require('node:path'),readline=require('node:readline');
const source=name=>fs.readFileSync(path.join(__dirname,'../src/'+name+'.js'),'utf8');
const code=[source('view').split('function replayProjection')[0],
  'const line=(a,b,f)=>a+(b-a)*f;',source('import').split('async function readTracks')[0]].join('\n');
const fromFeed=new Function(code+'\nreturn fromFeed')();
const lines=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
lines.on('line',line=>{
  const album=JSON.parse(line);
  const photos=fromFeed(album).media;
  if(photos.length!==album.media.length)throw Error('Invalid photo path');
  process.stdout.write(JSON.stringify(photos.map(({src,caption,activityTitle,lat,lon,video,routeIndex,at,how})=>
    ({src,caption,activityTitle,lat,lon,...(video?{video:true}:{}),...(process.argv.includes('--routes')?{routeIndex,at,...(at==null&&lat!=null?{how}:{})}:{})})))+'\n')
});
