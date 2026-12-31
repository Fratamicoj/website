// Minimal, read-only MVT decoder for the OpenMapTiles layers drawn by the journal.
// Geometry stays in tile-local coordinates. Omit IDs, unused fields and POIs.
const vectorTile=(()=>{
 const layers=new Set(['landuse','landcover','water','waterway','park','transportation','transportation_name','water_name','place','mountain_peak','boundary','building']);
 const fields=new Set(['class','subclass','name','name:en','name_en','rank','admin_level','ref','brunnel']);
 const utf8=new TextDecoder();
 function read(r){
  let v=0,k=1;
  for(let i=0;i<10;i++){
   if(r.i>=r.b.length)throw Error('Truncated vector tile');
   const n=r.b[r.i++];v+=(n&127)*k;
   if(n<128)return v;
   k*=128
  }
  throw Error('Invalid number')
 }
 function scan(b,visit){
  const r={b,i:0};
  while(r.i<b.length){
   const tag=read(r),wire=tag%8,id=Math.floor(tag/8);
   if(!id)throw Error('Invalid field');
   if(wire===0){visit(id,read(r));continue}
   if(![1,2,5].includes(wire))throw Error('Invalid wire type');
   const len=wire===2?read(r):wire===1?8:4;
   const stop=r.i+len;
   if(stop>b.length)throw Error('Invalid field size');
   if(wire===2)visit(id,b.subarray(r.i,stop));
   r.i=stop
  }
 }
 function value(bytes){
  let out;
  scan(bytes,(id,v)=>{if(id===1)out=utf8.decode(v);else if(id===4||id===5)out=v;else if(id===6)out=delta(v)});
  return out
 }
 const delta=n=>n%2?-(n+1)/2:n/2;
 function geometry(b){
  let x=0,y=0,line;
  const result=[],r={b,i:0};
  while(r.i<b.length){
   const tag=read(r),cmd=tag%8,n=Math.floor(tag/8);
   if(!n||n>65536)throw Error('Invalid vector geometry');
   if(cmd===7){if(line)line.push(line[0]);continue}
   if(cmd!==1&&cmd!==2)throw Error('Unsupported geometry command');
   for(let j=0;j<n;j++){
    x+=delta(read(r));y+=delta(read(r));
    if(cmd===1){line=[];result.push(line)}
    if(!line||Math.abs(x)>1e7||Math.abs(y)>1e7)throw Error('Invalid point');
    line.push([x,y])
   }
  }
  return result
 }
 return function decode(bytes){
  if(bytes.length>6000000)throw Error('Oversize tile');
  const output=[];
  scan(bytes,(tag,data)=>{
   if(tag!==3)return;
   let layer='',extent=4096;
   const features=[],keys=[],vals=[];
   scan(data,(key,val)=>{
    if(key===1)layer=utf8.decode(val);
    if(key===2)features.push(val);
    if(key===3)keys.push(utf8.decode(val));
    if(key===4)vals.push(val);
    if(key===5)extent=val
   });
   if(!layers.has(layer)||extent<1||extent>1048576)return;
   const cache=new Map();
   for(const feature of features){
    let type,geom;
    const props=Object.create(null);
    scan(feature,(key,v)=>{
     if(key===2){
      const r={b:v,i:0};
      while(r.i<v.length){
       const k=keys[read(r)],i=read(r);
       if(fields.has(k)&&i<vals.length){
        if(!cache.has(i))cache.set(i,value(vals[i]));
        props[k]=cache.get(i)
       }
      }
     }else if(key===3)type=v;
     else if(key===4)geom=v
    });
    if(!geom||!type)continue;
    const lines=geometry(geom);
    if(lines.length)output.push({layer,extent,type,lines,props})
   }
  });
  return output
 }
})();
