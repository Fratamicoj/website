// Exercise the same match logic used by the generated site, including repeat passes.
const fs=require('node:fs'),assert=require('node:assert/strict'),path=require('node:path');
const read=name=>fs.readFileSync(path.join(__dirname,'../src',name+'.js'),'utf8');
const code=[read('view').split('function replayProjection')[0],
 'const line=(a,b,f)=>a+(b-a)*f;',read('import').split('async function readTracks')[0],
 read('light').split('function photo(')[0],read('atlas').split('function sample(')[0]].join('\n');
const {fromFeed,groupTrip,hasMapPoint}=new Function(code+'\nreturn {fromFeed,groupTrip,hasMapPoint}')();
const leg=[[42,9],[42.01,9],[42.02,9]];
const item=(routeIndex,fields)=>({routeIndex,src:'media/'+routeIndex+'/1',...fields});
const t=groupTrip(fromFeed({title:'Two days',tracks:[leg,leg],media:[
 item(0,{lat:42.01,lon:9}),item(1,{lat:42.01,lon:9}),item(1,{title:'No position'})
]}));
assert.equal(t.routes.length,2);
assert.equal(t.routes[0].media.length,1);
assert.equal(t.routes[1].media.length,2);
assert.ok(Math.abs(t.media[0].at-.25)<.001);
assert.ok(Math.abs(t.media[1].at-.75)<.001);
assert.equal(t.media[2].at,null);
assert.equal(hasMapPoint(t.media[2]),false);
const mixed=groupTrip(fromFeed({tracks:[leg,leg],media:[item(1,{routeAt:.4})]}));
assert.ok(Math.abs(mixed.media[0].at-.7)<.001);
assert.ok(Math.abs(mixed.routes[1].media[0].at-.4)<.001);
const repeat=fromFeed({tracks:[[...leg,...leg.slice(0,2).reverse()]],media:[item(0,{lat:42.01,lon:9})]}).media[0];
assert.equal(repeat.how,'Multiple passes');
assert.equal(repeat.at,null);
assert.ok(hasMapPoint(repeat));
const off=fromFeed({tracks:[leg],media:[item(0,{lat:45,lon:9})]}).media[0];
assert.equal(hasMapPoint(off),false);
const shared=groupTrip(fromFeed({tracks:[leg],media:[
 item(0,{caption:'From the bridge',activityTitle:'Day one',at:.8}),
 item(0,{caption:'At sunrise',activityTitle:'Back again',at:.1})
]}));
assert.deepEqual(shared.routes[0].media.map(m=>shared.media[m.albumIndex].caption),['At sunrise','From the bridge']);
new Function(read('adventures'));
console.log('Source route, GPS-only, ambiguous replay, and unlocated gallery checks passed.');

const detail=read('detail');
const labels=detail.slice(detail.indexOf('function visitDate('),detail.indexOf('function showVisits('));
const {visitTitle,visitDate}=new Function(labels+'return {visitTitle,visitDate}')();
for(const year of [2026,2020,2019]){
 const tour={destination:'Tour de Palm Springs',date:year+'-02-08',title:year===2026?'Cycling Palm Springs':'Tour de Palm Springs'};
 assert.equal(visitTitle(tour),year+' Tour');
 assert.equal(visitDate(tour),'Feb 8');
}
assert.equal(visitTitle({date:'2024-07-01',title:'Cycling Corsica'}),'2024 · Cycling Corsica');
assert.match(visitDate({date:'2024-12-31',lastDay:'2025-01-02'}),/2024.*2025/);
