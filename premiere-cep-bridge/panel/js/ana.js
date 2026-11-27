// Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-27
// Panel logic: chat UI + local bridge (127.0.0.1, token) so the Claude CLI can drive Premiere through pr.mjs.
/* global require, window, document */
(function () {
  'use strict';
  const req = window.cep_node ? window.cep_node.require : require;
  const fs = req('fs'), path = req('path'), os = req('os'), http = req('http');
  const crypto = req('crypto'), cp = req('child_process'), readline = req('readline');

  const KOK = 'C:\\Araclar\\gece_panel';
  const CALISMA = path.join(KOK, 'calisma');
  const KOPRU = path.join(CALISMA, 'kopru.json');
  const OTURUM = path.join(CALISMA, 'oturum.json');
  const HOST_JSX = path.join(KOK, 'panel', 'jsx', 'host.jsx').replace(/\\/g, '/');
  const SISTEM = path.join(KOK, 'sistem.md');
  const LOG = path.join(CALISMA, 'panel_log.txt');
  fs.mkdirSync(path.join(CALISMA, 'uretilen'), { recursive: true });

  const $ = (id) => document.getElementById(id);
  const akis = $('akis'), girdi = $('girdi');
  let aktif = null, oturumId = null, claudeExe = null;

  function log(s) { try { fs.appendFileSync(LOG, new Date().toISOString() + ' ' + s + '\n'); } catch (e) { /* ignore */ } }
  function durum(sinif, yazi) { $('nokta').className = 'nokta ' + sinif; $('durumYazi').textContent = yazi; }
  function asagi() { akis.scrollTop = akis.scrollHeight; }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
  function md(s) {
    const parcalar = String(s).split(/```/);
    return parcalar.map((p, i) => {
      if (i % 2) { return '<pre>' + esc(p.replace(/^[a-z]*\n/i, '')) + '</pre>'; }
      return esc(p).replace(/`([^`\n]+)`/g, '<code>$1</code>')
        .replace(/\*\*([^*\n]+)\*\*/g, '<b>$1</b>')
        .replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g, '<a href="$2">$1</a>');
    }).join('');
  }
  function balon(sinif, metin, html) {
    const d = document.createElement('div');
    d.className = 'mesaj ' + sinif;
    if (html) { d.innerHTML = html; } else { d.textContent = metin; }
    akis.appendChild(d); asagi(); return d;
  }
  function aracSatiri(metin) {
    const d = document.createElement('div'); d.className = 'arac'; d.textContent = '⚙ ' + metin;
    akis.appendChild(d); asagi();
  }

  // ---------- ExtendScript ----------
  function jsx(kod) {
    return new Promise((res) => window.__adobe_cep__.evalScript(kod, (r) => res(r)));
  }
  async function hostYukle() {
    const t = await jsx('typeof GV');
    if (t !== 'object') { await jsx('$.evalFile("' + HOST_JSX + '")'); }
    return jsx('typeof GV');
  }

  // ---------- Bridge ----------
  const token = crypto.randomBytes(24).toString('hex');
  const sunucu = http.createServer((rq, rs) => {
    if (rq.method !== 'POST' || rq.url !== '/jsx' || rq.headers['x-gv-token'] !== token) {
      rs.statusCode = 403; rs.end('yasak'); return;
    }
    let govde = '';
    rq.setEncoding('utf8');
    rq.on('data', (c) => { govde += c; if (govde.length > 4e6) { rq.destroy(); } });
    rq.on('end', async () => {
      let o;
      try { o = JSON.parse(govde); } catch (e) { rs.statusCode = 400; rs.end('bozuk json'); return; }
      await hostYukle();
      const r = await jsx(String(o.script || ''));
      log('jsx ' + String(o.script).slice(0, 120) + ' -> ' + String(r).slice(0, 120));
      rs.setHeader('content-type', 'text/plain; charset=utf-8');
      rs.end(String(r));
      baglamYenile();
    });
  });
  sunucu.listen(0, '127.0.0.1', () => {
    fs.writeFileSync(KOPRU, JSON.stringify({ port: sunucu.address().port, token, zaman: new Date().toISOString() }));
    log('kopru port ' + sunucu.address().port);
  });
  window.addEventListener('unload', () => { try { fs.unlinkSync(KOPRU); } catch (e) { /* ignore */ } });

  // ---------- Claude CLI ----------
  function claudeBul() {
    const adaylar = [];
    const yerel = path.join(os.homedir(), '.local', 'bin', 'claude.exe');
    if (fs.existsSync(yerel)) { adaylar.push(yerel); }
    const veri = path.join(os.homedir(), 'AppData', 'Local', 'Claude-Data');
    const tara = (d, derinlik) => {
      if (derinlik > 4) { return; }
      let ic = [];
      try { ic = fs.readdirSync(d, { withFileTypes: true }); } catch (e) { return; }
      for (const g of ic) {
        const p = path.join(d, g.name);
        if (g.isDirectory()) { tara(p, derinlik + 1); } else if (g.name.toLowerCase() === 'claude.exe') { adaylar.push(p); }
      }
    };
    tara(veri, 0);
    adaylar.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs);
    return adaylar[0] || null;
  }

  function oturumOku() { try { oturumId = JSON.parse(fs.readFileSync(OTURUM, 'utf8')).id || null; } catch (e) { oturumId = null; } }
  function oturumYaz(id) { oturumId = id; fs.writeFileSync(OTURUM, JSON.stringify({ id, zaman: new Date().toISOString() })); }

  function girisDugmesi(baloncuk) {
    const b = document.createElement('button');
    b.className = 'giris-dugme'; b.textContent = 'Giriş yap (tarayıcıda açılır)';
    b.onclick = () => {
      cp.spawn('cmd.exe', ['/c', 'start', '"Gece Vardiyasi - Giris"', 'cmd', '/k', '"' + claudeExe + '"'],
        { detached: true, windowsVerbatimArguments: true, cwd: CALISMA }).unref();
    };
    baloncuk.appendChild(document.createElement('br'));
    baloncuk.appendChild(b);
  }

  async function gonder() {
    const metin = girdi.value.trim();
    if (!metin || aktif) { return; }
    if (!claudeExe) { balon('hata', 'Claude CLI bulunamadı.'); return; }
    girdi.value = '';
    balon('sen', metin);

    let ozet = '';
    try { await hostYukle(); ozet = await jsx('GV.kisaBaglam()'); } catch (e) { ozet = '{}'; }
    const istem = '[Premiere baglami: ' + ozet + ']\n\n' + metin;

    let sistem = '';
    try { sistem = fs.readFileSync(SISTEM, 'utf8'); } catch (e) { /* none */ }
    const args = ['-p', '--output-format', 'stream-json', '--verbose', '--include-partial-messages',
      '--permission-mode', 'bypassPermissions'];
    if (sistem) { args.push('--append-system-prompt', sistem); }
    if (oturumId) { args.push('--resume', oturumId); }

    durum('calisiyor', 'düşünüyor…');
    $('durdur').disabled = false; $('gonder').disabled = true;
    const env = Object.assign({}, process.env, { GV_KOPRU: KOPRU });
    aktif = cp.spawn(claudeExe, args, { cwd: CALISMA, env, windowsHide: true });
    aktif.stdin.end(istem, 'utf8');
    log('gonder pid ' + aktif.pid + ' resume=' + oturumId);

    let akan = null, akanMetin = '', sonBalon = null, hataMetni = '';
    const akanIdler = new Set();
    readline.createInterface({ input: aktif.stdout }).on('line', (satir) => {
      let o; try { o = JSON.parse(satir); } catch (e) { return; }
      if (o.type === 'system' && o.subtype === 'init' && o.session_id) { oturumYaz(o.session_id); }
      else if (o.type === 'stream_event' && o.event) {
        const ev = o.event;
        if (ev.type === 'message_start' && ev.message) { akanIdler.add(ev.message.id); }
        else if (ev.type === 'content_block_start' && ev.content_block && ev.content_block.type === 'text') {
          akanMetin = ''; akan = balon('ben', '');
        } else if (ev.type === 'content_block_delta' && ev.delta && ev.delta.type === 'text_delta' && akan) {
          akanMetin += ev.delta.text; akan.textContent = akanMetin; asagi();
        } else if (ev.type === 'content_block_stop' && akan) {
          akan.innerHTML = md(akanMetin); sonBalon = akan; akan = null;
        }
      } else if (o.type === 'assistant' && o.message) {
        const akti = akanIdler.has(o.message.id);
        for (const b of o.message.content || []) {
          if (b.type === 'text' && !akti && b.text) { sonBalon = balon('ben', '', md(b.text)); }
          else if (b.type === 'tool_use') {
            const g = b.input || {};
            const ayrinti = g.command || g.file_path || g.pattern || g.description || g.url || '';
            aracSatiri(b.name + (ayrinti ? ': ' + String(ayrinti).replace(/\s+/g, ' ').slice(0, 140) : ''));
            durum('calisiyor', b.name + '…');
          }
        }
      } else if (o.type === 'result') {
        if (o.session_id) { oturumYaz(o.session_id); }
        if (o.is_error) {
          const r = String(o.result || o.subtype || 'hata');
          // The CLI often already printed the same text as an assistant message: reuse that bubble.
          let h = sonBalon && sonBalon.textContent.trim() === r.trim() ? sonBalon : null;
          if (h) { h.className = 'mesaj hata'; } else { h = balon('hata', r); }
          if (/log ?in/i.test(r)) { girisDugmesi(h); }
        }
        const sure = o.duration_ms ? (o.duration_ms / 1000).toFixed(1) + ' sn' : '';
        if (sure) { durum('hazir', 'hazır · son ' + sure); }
      }
    });
    aktif.stderr.on('data', (d) => { hataMetni += d.toString(); });
    aktif.on('error', (e) => { balon('hata', 'Başlatılamadı: ' + e.message); });
    aktif.on('close', (kod) => {
      log('bitti kod ' + kod + (hataMetni ? ' stderr ' + hataMetni.slice(0, 300) : ''));
      if (kod && hataMetni && !sonBalon) { balon('hata', hataMetni.slice(0, 800)); }
      aktif = null;
      $('durdur').disabled = true; $('gonder').disabled = false;
      if ($('nokta').classList.contains('calisiyor')) { durum(kod ? 'hata' : 'hazir', kod ? 'durdu (' + kod + ')' : 'hazır'); }
      baglamYenile();
    });
  }

  function durdur() {
    if (!aktif) { return; }
    try { cp.spawn('taskkill', ['/PID', String(aktif.pid), '/T', '/F'], { windowsHide: true }); } catch (e) { /* ignore */ }
    balon('sistem', 'durduruldu');
  }

  async function baglamYenile() {
    try {
      const o = JSON.parse(await jsx('GV.kisaBaglam()'));
      $('baglam').textContent = o.sekans
        ? 'sekans: ' + o.sekans + ' · ' + o.oynatmaSn + ' sn' + (o.secili && o.secili.length ? ' · seçili: ' + o.secili.join(', ') : '')
        : 'açık sekans yok';
    } catch (e) { $('baglam').textContent = 'bağlam okunamadı'; }
  }

  // ---------- Wiring ----------
  $('gonder').onclick = gonder;
  $('durdur').onclick = durdur;
  $('yeni').onclick = () => {
    if (aktif) { return; }
    try { fs.unlinkSync(OTURUM); } catch (e) { /* ignore */ }
    oturumId = null; akis.innerHTML = ''; balon('sistem', 'yeni sohbet 🖤');
  };
  girdi.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); gonder(); }
  });
  akis.addEventListener('click', (e) => {
    const a = e.target.closest('a');
    if (a) { e.preventDefault(); cp.spawn('explorer.exe', [a.href], { detached: true }).unref(); }
  });

  (async () => {
    claudeExe = claudeBul();
    oturumOku();
    const t = await hostYukle();
    if (!claudeExe) { durum('hata', 'Claude CLI yok'); balon('hata', 'claude.exe bulunamadı.'); }
    else if (t !== 'object') { durum('hata', 'jsx yüklenmedi'); balon('hata', 'host.jsx yüklenemedi (' + t + ')'); }
    else { durum('hazir', 'hazır'); }
    balon('sistem', oturumId ? 'kaldığımız yerden devam 🦇' : 'hazırım 🦇');
    baglamYenile();
    setInterval(() => { if (!aktif) { baglamYenile(); } }, 3000);
    log('panel acildi exe=' + claudeExe);
  })();
}());
