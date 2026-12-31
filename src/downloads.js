
function downloadBlob(name,value,type){
 const link=document.createElement('a');
 link.href=URL.createObjectURL(new Blob([value],{type}));link.download=name;link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),30000)
}
function routeXML(t){
 const target=selected<0?t.routes:[t.routes[selected]];
 const lines=target.map(r=>`<trk><name>${esc(r.title)}</name><type>${esc(r.kind)}</type><trkseg>\n`+
  r.points.map(p=>`<trkpt lat="${p[0]}" lon="${p[1]}">${p[2]==null?'':`<ele>${p[2]}</ele>`}${p[3]?`<time>${new Date(p[3]).toISOString()}</time>`:''}</trkpt>`).join('\n')+'\n</trkseg></trk>').join('\n');
 const source=t.sources?.length?`<desc>Example route data from ${esc([...new Set(t.sources)].join(' '))}. See the journal for full attribution.</desc>`:'';
 return `<?xml version="1.0" encoding="UTF-8"?>\n<gpx xmlns="http://www.topografix.com/GPX/1/1" version="1.1" creator="Fratamico Adventures"><metadata><name>${esc(t.title)}</name>${source}</metadata>\n${lines}\n</gpx>`
}
function exampleJSON(){
 const t=samples[0];
 return JSON.stringify([{id:t.id,title:t.title,kind:t.kind,region:t.region,date:t.date,names:undefined,routeNames:t.names,cover:t.cover,tracks:t.routes.map(r=>r.points.map(p=>[p[0],p[1],p[2],p[3]])),media:t.media.map(m=>({src:m.src,title:m.title,at:m.at})),sources:t.sources}],null,2)
}
$('routeFile').onclick=()=>{
 const target=trip.routes[selected]||trip;
 downloadBlob(target.title.replace(/[^a-z0-9]+/ig,'-')+'.gpx',routeXML(trip),'application/gpx+xml')
};

