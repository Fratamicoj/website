// Check the exact file that Pages serves, without requiring access to the family library.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, '..', 'index.html'), 'utf8');
const readFeed = (page, id) => {
  const marker = '<script id="' + id + '" type="application/json">';
  assert.ok(page.includes(marker), 'Missing ' + id);
  return JSON.parse(page.split(marker)[1].split('</script>')[0]);
};
const visits = readFeed(html, 'tripFeed');
assert.ok(visits.length, 'The family homepage must contain mapped visits.');
assert.ok(!html.includes('Private preview') && !html.includes('file:///'));
assert.deepEqual(readFeed(html, 'photoFeed'), [], 'Maps-only releases exclude family photos.');
assert.deepEqual(readFeed(html, 'mapFeed'), [], 'No new map pins are part of this release.');
assert.ok(html.includes('Where we <i>went</i>'));
assert.ok(html.includes('Fit all routes'));
assert.ok(html.includes('See adventure') && html.includes('See adventures'));
assert.doesNotMatch(html, /Open album|>Stories<|\b(?:Mom|Dad)\b|\/Users\//i);
const ids = new Set();
for (const visit of visits) {
  assert.match(visit.id, /^family-visit-[a-z0-9-]+$/);
  assert.ok(!ids.has(visit.id));
  ids.add(visit.id);
  assert.equal(visit.media.length, 0, 'The maps-only build must exclude private media.');
  assert.ok(visit.tracks.length > 0);
  for (const leg of visit.tracks) {
    assert.ok(leg.length >= 2);
    assert.ok(leg.every(p => p.length === 4 && p[3] === null), 'Unexpected recording timestamps.');
  }
}
const encoded = html.split('frame.srcdoc=')[1].split(';\n})();')[0];
const frame = JSON.parse(encoded);
assert.ok(!frame.includes('href="Library.html"'));
const sections = readFeed(frame, 'feed');
for (const visit of sections.flat()) {
  assert.ok(visit.url.startsWith('index.html#trip/'));
  assert.ok(ids.delete(visit.url.split('#trip/')[1]), 'Unknown or repeated visit');
}
assert.equal(ids.size, 0, 'Some visits are unreachable from the destination index.');
const source = fs.readFileSync(path.join(__dirname, '..', 'src', 'icons.js'), 'utf8');
const {icon, glyph} = new Function(source + '\nreturn {icon,glyph}')();
const names = ['All', 'Mixed', 'Downhill', 'Cross-country', 'Snowshoe', 'Hiking', 'Biking'];
assert.equal(new Set(names.map(icon)).size, names.length);
for (const name of names) {
  assert.ok(Object.hasOwn(glyph, name) && glyph[name].length > 0);
  assert.ok(html.includes(glyph[name]) && frame.includes(glyph[name]), 'Outdated icon for ' + name);
}
for (const page of [html, frame]) {
  for (const match of page.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(match[1]);
}
console.log('Public homepage verified with ' + visits.length + ' visits and seven distinct activity icons.');
