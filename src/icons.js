// Shared by the journal, route labels, and seasonal heatmaps.
const glyph={
play:'<path fill="currentColor" stroke="none" d="M5.5 4.5Q5.5 1.9 8 3.2L21 10.6Q23.2 12 21 13.4L8 20.8Q5.5 22.1 5.5 19.5Z"/>',
pause:'<path stroke-width="4" d="M8 5v14M16 5v14"/>',
pin:'<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.8"/>',
map:'<path d="m2 5 6-2 8 3 6-2v15l-6 2-8-3-6 2zM8 3v15M16 6v15"/>',
photos:'<rect x="5" y="3" width="17" height="15" rx="2.5"/><circle cx="10" cy="8" r="1.5"/><path d="m6 16 4-4 3 2 4-5 5 5M2 7v11a3 3 0 0 0 3 3h13"/>',
All:'<rect x="3" y="3" width="7" height="7" rx="1.6"/><rect x="14" y="3" width="7" height="7" rx="1.6"/><rect x="3" y="14" width="7" height="7" rx="1.6"/><rect x="14" y="14" width="7" height="7" rx="1.6"/>',
Mixed:'<path d="M2 6h3c5 0 8 12 13 12h4m-3-3 3 3-3 3M2 18h3q2.6 0 5-3.5M14 9.5Q16.4 6 18 6h4m-3-3 3 3-3 3"/>',
Downhill:'<circle cx="15.7" cy="4.2" r="2.15" fill="currentColor" stroke="none"/><path d="m12.6 7-5.8 4.1 7 2.5-4.2 4.8M12.6 7l3.2 3.7 4.6-1.5M3 5l12.8 5.7M1.8 15.7l16.4 5.7q2.5.9 3.9-1.2"/>',
'Cross-country':'<circle cx="14.1" cy="3.6" r="2.1" fill="currentColor" stroke="none"/><path d="m12.3 7-2.9 6.2L4 18.5m5.4-5.3 5.5 2.2 1.6 5M6.5 10.2 12.3 7l3.6 3.3 4.4-3.1M6.5 10.2 1.5 16M20.3 7.2 18.6 17M6 20.5h14.4q1.6 0 2.2-1.5"/>',
Snowshoe:'<g transform="rotate(28 12 12)"><path d="M6.1 8.4C6.1 4 8.4 1.6 12 1.6S17.9 4 17.9 8.4c0 6.8-2.5 10.2-5.9 14-3.4-3.8-5.9-7.2-5.9-14Z"/><path d="M6.2 8h11.6M8 15h8M8.4 8l7.2 7M15.6 8l-7.2 7"/></g>',
Hiking:'<circle cx="13.3" cy="3.6" r="2.1" fill="currentColor" stroke="none"/><path d="m11.8 7-1.4 7.6-4.2 7m4.2-7 4.5 2.4.7 5M11.8 7l3.6 4.5h4.1M18.7 8l1.5 14M8 6l-2.4.8L4 13l3.2.7L9 6.3Z"/>',
Cycling:'<circle cx="5.2" cy="16.4" r="4"/><circle cx="18.8" cy="16.4" r="4"/><path d="m5.2 16.4 4-8.1 3.5 8.1H5.2Zm7.5 0 4-8.1H9.2m9.6 8.1-3-11.7h-3M6.9 5.3h4"/>',
Skiing:'<path d="M6 21 16 4q1.2-2 3.8-2M18 21 8 4Q6.8 2 4.2 2M4.8 17l5.1 3M14.1 20l5.1-3"/>',
Snowboarding:'<circle cx="14.7" cy="4.2" r="2" fill="currentColor" stroke="none"/><path d="M3 9l9-2 4 3 5 1M12 7l-2 5-4 2-1 3m5-5 6 2-1 5M2 16.2q-1 2 2 2.6l14.4 3q3 .5 3.5-2.3"/>',
Running:'<circle cx="15" cy="4" r="2" fill="currentColor" stroke="none"/><path d="M3 13l5-5 5 1 4 4h5M13 9l-4 6 5 2 2 5M9 15l-3 4H1"/>',
Other:'<circle cx="12" cy="12" r="9.5"/><path d="m15.8 8.2-2.1 5.5-5.5 2.1 2.1-5.5Z"/>',
route:'<circle cx="5.5" cy="18" r="3"/><circle cx="18.5" cy="5.5" r="3"/><path d="M8.5 18h10a3 3 0 0 0 0-6H6a3.25 3.25 0 0 1 0-6.5h9.5"/>',
mountain:'<path d="M1 19 10 4l5 8 3-4 5 11H1Zm6-10 3 3 2.5-3m0 7 2.5-4"/>',
time:'<circle cx="12" cy="12" r="9.5"/><path d="M12 6v6l4 2"/>',
prev:'<path d="m15 6-6 6 6 6"/>',next:'<path d="m9 6 6 6-6 6"/>',
up:'<path d="M12 20V4m-7 7 7-7 7 7"/>',
close:'<path d="m6 6 12 12M6 18 18 6"/>',plus:'<path d="M12 4v16M4 12h16"/>',menu:'<path d="M3 6h18M3 12h18M3 18h18"/>',
expand:'<path d="M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5"/>',
camera:'<rect x="2" y="6" width="20" height="15" rx="3"/><circle cx="12" cy="13.5" r="4"/><path d="m7 6 2-3h6l2 3"/>'
};
const icon=name=>'<svg aria-hidden="true" class="ic" viewBox="0 0 24 24">'+(Object.hasOwn(glyph,name)?glyph[name]:glyph.Other)+'</svg>';
