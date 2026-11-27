// Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-27
// Premiere control from the shell, through the Gece Vardiyasi panel's local bridge.
// Usage:
//   node pr.mjs baglam                          full sequence context (tracks, clips, playhead, selection) as JSON
//   node pr.mjs yerlestir <file> <v|a> <track> <seconds>   import (into bin "Gece Vardiyasi") and overwrite onto track
//   node pr.mjs oynatma <seconds>               move the playhead
//   node pr.mjs kare <out.png> [seconds]        export the frame under the playhead (or at seconds) as PNG
//   node pr.mjs jsx "<extendscript>"            run raw ExtendScript (ES3) and print its return value
//   node pr.mjs jsxdosya <file.jsx>             run an ExtendScript file
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';

const KOPRU = process.env.GV_KOPRU || 'C:\\Araclar\\gece_panel\\calisma\\kopru.json';

function kopru() {
  try { return JSON.parse(fs.readFileSync(KOPRU, 'utf8')); }
  catch { throw new Error('Kopru yok: Premiere acik ve "Gece Vardiyasi" paneli acik olmali (' + KOPRU + ')'); }
}

function jsx(script) {
  const k = kopru();
  const body = JSON.stringify({ script });
  return new Promise((res, rej) => {
    const r = http.request({
      host: '127.0.0.1', port: k.port, path: '/jsx', method: 'POST', timeout: 120000,
      headers: { 'content-type': 'application/json', 'x-gv-token': k.token, 'content-length': Buffer.byteLength(body) },
    }, (resp) => {
      let d = ''; resp.setEncoding('utf8');
      resp.on('data', (c) => { d += c; });
      resp.on('end', () => (resp.statusCode === 200 ? res(d) : rej(new Error('HTTP ' + resp.statusCode + ': ' + d))));
    });
    r.on('timeout', () => r.destroy(new Error('zaman asimi')));
    r.on('error', (e) => rej(new Error('Panele ulasilamadi (' + e.message + '). Panel acik mi?')));
    r.end(body);
  });
}

const s = (x) => JSON.stringify(x);
const sayi = (x, ad) => { const n = Number(x); if (!Number.isFinite(n)) { throw new Error(ad + ' sayi olmali: ' + x); } return n; };
const [komut, ...a] = process.argv.slice(2);

async function calistir() {
  switch (komut) {
    case 'baglam': return jsx('GV.baglam()');
    case 'yerlestir': {
      if (a.length < 4) { throw new Error('kullanim: yerlestir <dosya> <v|a> <iz> <saniye>'); }
      const tur = a[1] === 'a' ? 'a' : 'v';
      return jsx(`GV.yerlestir(${s(path.resolve(a[0]))},${s(tur)},${sayi(a[2], 'iz')},${sayi(a[3], 'saniye')})`);
    }
    case 'oynatma': return jsx(`GV.oynatma(${sayi(a[0], 'saniye')})`);
    case 'kare': {
      if (!a[0]) { throw new Error('kullanim: kare <cikti.png> [saniye]'); }
      const cikti = path.resolve(a[0]);
      const sn = a[1] !== undefined ? sayi(a[1], 'saniye') : 'null';
      // Premiere's QE exportFramePNG appends ".png" itself, so pass the path without it.
      const r = await jsx(`GV.kare(${s(cikti.replace(/\.png$/i, ''))},${sn})`);
      for (let i = 0; i < 40 && !fs.existsSync(cikti); i++) { await new Promise((z) => setTimeout(z, 250)); }
      return r + (fs.existsSync(cikti) ? '' : '\n(uyari: PNG henuz olusmadi)');
    }
    case 'jsx': return jsx(a.join(' '));
    case 'jsxdosya': return jsx(fs.readFileSync(a[0], 'utf8'));
    default:
      return 'komutlar: baglam | yerlestir <dosya> <v|a> <iz> <sn> | oynatma <sn> | kare <png> [sn] | jsx "<kod>" | jsxdosya <dosya>';
  }
}

calistir().then((r) => { process.stdout.write(String(r) + '\n'); })
  .catch((e) => { process.stderr.write('HATA: ' + e.message + '\n'); process.exit(1); });
