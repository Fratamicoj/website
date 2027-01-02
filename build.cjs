// Build the self-contained, offline journal with Node's standard library.
const fs = require('node:fs');
const path = require('node:path');
const read = (file, encoding='utf8') => fs.readFileSync(path.join(__dirname, 'src', file), encoding);
const typeFace = (family, key, style, weight) =>
  "@font-face{font-family:'"+family+"';src:url(data:font/woff;base64,"+
  read('fonts/'+key+'.woff', 'base64')+") format('woff');font-style:"+style+
  ";font-weight:"+weight+";font-display:swap}";
const fontLicense = file => read(file).split(/\r?\n/).map(line => line.trimEnd()).join('\n');
const fonts = typeFace('Instrument','display','normal','400')
  + typeFace('Instrument','italic','italic','400')
  + typeFace('DM','sans','normal','100 900')
  + '\n/* '+fontLicense('fonts/ilicense.txt')+'\n'+fontLicense('fonts/slicense.txt')+' */';
const styles = [fonts, read('editorial.css'), read('polish.css'), read('maps.css'), read('cycling.css'), read('editorial-stories.css')].join('\n');
const scripts = ['home','backToTop','light','view','import','atlas','cycling','editorial-stories','places','vector','maps','detail','downloads','edit']
  .map(name => read(name+'.js').replace('/* MOUNTAIN */{}',()=>read('mammoth.json').trim()).replace('/* GEODATA */{}', () => read('routeData.json'))).join('\n');
const files = fs.readdirSync(path.join(__dirname, 'src/media')).filter(n => /\.(mp4|webp)$/.test(n)).sort();
const assets = Object.fromEntries(files.map(file => [
  path.parse(file).name,
  'data:'+(file.endsWith('.webp') ? 'image/webp' : 'video/mp4')+';base64,'+read('media/'+file, 'base64')
]));
const page = read('page.html')
  .replace('{{favicon}}', () => read('favicon.svg', 'base64'))
  .replace('{{tandem}}', () => read('tandem.svg').trim())
  .replace('/* NEWSTYLE */', () => styles)
  .replace('/* MORESTYLES */', () => read('extra.css'))
  .replace('/* ATLASSTYLE */', () => read('atlas.css'))
  .replace('<!-- DIALOGS -->', () => read('light.html') + read('view.html'))
  .replace('/* ICONS */', () => read('icons.js'))
  .replace('/* ASSETS */{}', () => JSON.stringify(assets))
  + scripts + '\n</script></body></html>';
new Function(page.split('<script>')[1].split('</script>')[0]); // Syntax check only
// The public homepage is produced separately from approved family routes.
const target = path.join(__dirname, 'examples', 'demo.html');
if (process.argv.includes('--check')) {
  if (fs.readFileSync(target, 'utf8') !== page) throw Error('Run node build.cjs to update examples/demo.html.');
  console.log('examples/demo.html matches the source and embedded assets.');
} else {
  fs.mkdirSync(path.dirname(target), {recursive:true});
  fs.writeFileSync(target, page);
  console.log('Built examples/demo.html with '+files.length+' sample media files.');
}
