const $all=s=>[...document.querySelectorAll(s)];
let aboutSources=[];
const esc=v=>String(v??'').replace(/[&<>"']/g,ch=>'&#'+ch.charCodeAt(0)+';');
const makeStats=t=>[[t.kind,t.kind],['route',t.miles.toFixed(1)+' mi'],['mountain',t.gain==null?'':t.gain.toLocaleString('en-US')+' ft'+(t.kind==='Skiing'?' ↓':' gain')],['time',t.duration]].filter(a=>a[1]).map(([i,v])=>'<span class="stat">'+icon(i)+esc(v)+'</span>').join('');
function adventureYears(t){
 const last=(t.lastDay||t.date||'').slice(0,4);
 if(!recurringLabel(t))return last;
 // Grouped visits are newest first. Local collections already span all seasons.
 const first=(t.visits?.at(-1)?.date||t.date||'').slice(0,4);
 return first&&last&&first!==last?first+'–'+last:first||last
}
const shortDate=t=>t.date?new Date(t.date.slice(0,10)+'T12:00:00').toLocaleDateString('en-US',{month:'long',year:'numeric'}):'';
// Seasonal collections can be local albums, grouped visits, or a regional pin.
// Separate trips linked by “All visits” keep their own dates and titles.
const recurringLabel=t=>t.visits||t.section==='place'||t.summary?.section==='place'?'Recurring adventure':'';
function fallbackCover(t){
 const tones=t.kind==='Skiing'?['#233c58','#97b9d1']:t.kind==='Cycling'?['#29443e','#90aa8a']:['#354b40','#9caa82'];
 return 'data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="600"><defs><linearGradient id="a" x2="1" y2="1"><stop stop-color="'+tones[0]+'"/><stop offset="1" stop-color="'+tones[1]+'"/></linearGradient></defs><rect width="1200" height="600" fill="url(#a)"/>'+Array.from({length:35},(_,i)=>'<path d="M0 '+(50+i*25)+' Q200 '+(320+16*i)+' 500 '+(100+i*17)+' T1200 '+(i*19-20)+'" stroke="#ffffff28" stroke-width="1.4" fill="none"/>').join('')+'</svg>')
}
