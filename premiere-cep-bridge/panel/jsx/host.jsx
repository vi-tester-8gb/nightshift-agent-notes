// Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-27
// Premiere Pro ExtendScript side of the "Gece Vardiyasi" panel. ES3: no JSON object, so a tiny serializer lives here.
var GV = (function () {
    var TICKS = 254016000000;

    function q(s) {
        s = String(s);
        return '"' + s.replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\r/g, '\\r')
            .replace(/\n/g, '\\n').replace(/\t/g, '\\t') + '"';
    }
    function js(v) {
        if (v === null || v === undefined) { return 'null'; }
        var t = typeof v;
        if (t === 'number') { return isFinite(v) ? String(v) : 'null'; }
        if (t === 'boolean') { return v ? 'true' : 'false'; }
        if (t === 'string') { return q(v); }
        var i, a = [];
        if (v instanceof Array) {
            for (i = 0; i < v.length; i++) { a.push(js(v[i])); }
            return '[' + a.join(',') + ']';
        }
        for (var k in v) { if (v.hasOwnProperty(k)) { a.push(q(k) + ':' + js(v[k])); } }
        return '{' + a.join(',') + '}';
    }
    function yuvarla(x) { return Math.round(x * 1000) / 1000; }
    function sn(t) { try { return yuvarla(parseFloat(t.seconds)); } catch (e) { return null; } }
    function hata(e) { return js({ hata: String(e) }); }
    function sekans() {
        var s = app.project.activeSequence;
        if (!s) { throw new Error('Acik bir sekans yok'); }
        return s;
    }
    function norm(p) { return String(p).replace(/\//g, '\\').toLowerCase(); }

    function klipler(track, sinir) {
        var out = [], n = track.clips.numItems;
        for (var i = 0; i < n && i < sinir; i++) {
            var c = track.clips[i], dosya = null, sec = false;
            try { dosya = c.projectItem ? c.projectItem.getMediaPath() : null; } catch (e1) {}
            try { sec = c.isSelected(); } catch (e2) {}
            out.push({ ad: c.name, basSn: sn(c.start), bitisSn: sn(c.end), kaynakGirisSn: sn(c.inPoint), dosya: dosya, secili: sec });
        }
        return { klipler: out, toplam: n, kesildi: n > sinir };
    }

    function baglam() {
        try {
            var r = { proje: app.project ? app.project.path : null, sekans: null };
            var s = app.project.activeSequence;
            if (!s) { return js(r); }
            var fps = null;
            try { var fr = s.getSettings().videoFrameRate; fps = yuvarla(1 / parseFloat(fr.seconds)); } catch (e0) {}
            var giris = null, cikis = null;
            try { giris = sn(s.getInPointAsTime()); cikis = sn(s.getOutPointAsTime()); } catch (e1) {}
            if (giris !== null && giris < 0) { giris = null; }   // Premiere reports unset in/out as a large negative
            if (cikis !== null && cikis < 0) { cikis = null; }
            r.sekans = {
                ad: s.name, fps: fps,
                genislik: s.frameSizeHorizontal, yukseklik: s.frameSizeVertical,
                oynatmaSn: sn(s.getPlayerPosition()), girisSn: giris, cikisSn: cikis,
                sureSn: yuvarla(parseFloat(s.end) / TICKS),
                video: [], ses: [], secili: []
            };
            var i;
            for (i = 0; i < s.videoTracks.numTracks; i++) {
                var vk = klipler(s.videoTracks[i], 40); vk.no = i + 1; vk.ad = s.videoTracks[i].name;
                r.sekans.video.push(vk);
            }
            for (i = 0; i < s.audioTracks.numTracks; i++) {
                var ak = klipler(s.audioTracks[i], 40); ak.no = i + 1; ak.ad = s.audioTracks[i].name;
                r.sekans.ses.push(ak);
            }
            try {
                var sel = s.getSelection();
                for (i = 0; i < sel.length; i++) {
                    r.sekans.secili.push({ ad: sel[i].name, basSn: sn(sel[i].start), bitisSn: sn(sel[i].end) });
                }
            } catch (e2) {}
            return js(r);
        } catch (e) { return hata(e); }
    }

    function kisaBaglam() {
        try {
            var s = app.project.activeSequence;
            if (!s) { return js({ sekans: null }); }
            var sec = [];
            try { var sel = s.getSelection(); for (var i = 0; i < sel.length && i < 5; i++) { sec.push(sel[i].name); } } catch (e1) {}
            return js({ sekans: s.name, oynatmaSn: sn(s.getPlayerPosition()), secili: sec });
        } catch (e) { return hata(e); }
    }

    function binBul(ad) {
        var kok = app.project.rootItem;
        for (var i = 0; i < kok.children.numItems; i++) {
            var c = kok.children[i];
            if (c.type === ProjectItemType.BIN && c.name === ad) { return c; }
        }
        var b = kok.createBin(ad);
        if (b) { return b; }
        for (var j = 0; j < kok.children.numItems; j++) {
            var d = kok.children[j];
            if (d.type === ProjectItemType.BIN && d.name === ad) { return d; }
        }
        return kok;
    }
    function binde(bin, yol) {
        for (var i = bin.children.numItems - 1; i >= 0; i--) {
            var it = bin.children[i];
            try { if (it.type !== ProjectItemType.BIN && norm(it.getMediaPath()) === norm(yol)) { return it; } } catch (e) {}
        }
        return null;
    }
    function ithal(yol) {
        var f = new File(yol);
        if (!f.exists) { throw new Error('Dosya yok: ' + yol); }
        var bin = binBul('Gece Vardiyasi');
        var it = binde(bin, f.fsName);
        if (it) { return it; }
        app.project.importFiles([f.fsName], true, bin, false);
        it = binde(bin, f.fsName);
        if (!it) { throw new Error('Ice aktarildi ama projede bulunamadi: ' + f.fsName); }
        return it;
    }
    function izSagla(s, tur, no) {
        var izler = tur === 'a' ? s.audioTracks : s.videoTracks;
        if (no <= izler.numTracks) { return; }
        var eksik = no - izler.numTracks;
        app.enableQE();
        var qs = qe.project.getActiveSequence();
        if (tur === 'a') { qs.addTracks(0, 0, eksik, 1, s.audioTracks.numTracks); }
        else { qs.addTracks(eksik, s.videoTracks.numTracks, 0); }
        izler = tur === 'a' ? s.audioTracks : s.videoTracks;
        if (no > izler.numTracks) { throw new Error('Iz eklenemedi (' + tur + no + ')'); }
    }

    // tur: 'v' (video) or 'a' (audio); no: 1-based track number; saniye: timeline position in seconds
    function yerlestir(yol, tur, no, saniye) {
        try {
            var s = sekans();
            var it = ithal(yol);
            izSagla(s, tur, no);
            var iz = (tur === 'a' ? s.audioTracks : s.videoTracks)[no - 1];
            var once = iz.clips.numItems;
            try { iz.overwriteClip(it, saniye); }
            catch (e1) { var t = new Time(); t.seconds = saniye; iz.overwriteClip(it, t.ticks); }
            return js({ ok: true, iz: tur + no, saniye: saniye, ad: it.name, klipSayisi: iz.clips.numItems, onceki: once });
        } catch (e) { return hata(e); }
    }

    function oynatma(saniye) {
        try {
            var s = sekans(); var t = new Time(); t.seconds = saniye;
            s.setPlayerPosition(t.ticks);
            return js({ ok: true, oynatmaSn: sn(s.getPlayerPosition()) });
        } catch (e) { return hata(e); }
    }

    // Exports the frame under the playhead (or at saniye) as PNG via the QE DOM.
    function kare(yol, saniye) {
        try {
            var s = sekans();
            if (saniye !== null && saniye !== undefined && !isNaN(saniye)) {
                var t = new Time(); t.seconds = saniye; s.setPlayerPosition(t.ticks);
            }
            app.enableQE();
            var qs = qe.project.getActiveSequence();
            qs.exportFramePNG(qs.CTI.timecode, yol);
            return js({ ok: true, dosya: yol, oynatmaSn: sn(s.getPlayerPosition()) });
        } catch (e) { return hata(e); }
    }

    return { js: js, baglam: baglam, kisaBaglam: kisaBaglam, yerlestir: yerlestir, oynatma: oynatma, kare: kare };
}());
