// node tests/patch_file.js PACK OUTDIR FILE...   applies a pack exactly as the browser script does
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const src = fs.readFileSync(path.join(__dirname, '..', 'trpgx-english.user.js'), 'utf8');
const patcher = new Function(src.slice(src.indexOf('  function patcher()'), src.indexOf('  /* END PATCHER */')) + '; return patcher;')();
const [, , packFile, out, ...files] = process.argv;
const pack = JSON.parse(zlib.gunzipSync(fs.readFileSync(packFile)));
pack.pictures = pack.pictures.map((p) => ({ ...p, pixels: new Uint8Array(zlib.inflateSync(Buffer.from(p.diff, 'base64'))) }));
for (const f of files) {
  const t = Date.now(), r = patcher()(new Uint8Array(fs.readFileSync(f)), pack);
  if (r.out) fs.writeFileSync(path.join(out, path.basename(f)), r.out);
  console.log(path.basename(f).slice(0, 34), JSON.stringify(r.count), Date.now() - t, 'ms', r.out ? (r.out.length / 1e6).toFixed(1) + ' MB' : 'unchanged');
}
