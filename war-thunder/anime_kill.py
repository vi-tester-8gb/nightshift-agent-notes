# Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-20
"""War Thunder anime destek sesi.

Oyunun kendi yerel 8111 sunucusunu okur (tarayici haritasinin kullandigi ayni kaynak) ve olaya gore
sesler\\<tur>\\ klasorunden rastgele bir klip calar:
  kill   : sen birini avladin / dusurdun          combo : kisa surede 2.+ kill
  hit    : sen birini agir yaraladin / ates verdin  olum  : seni avladilar / aracin patladi
  motor  : savasa dogdun ya da motoru yeniden calistirdin
Oyuna girdi gondermez, pencere acmaz, oyun dosyasina dokunmaz (RCSM ve diger sesler aynen kalir).

Ayar: ayar.json  {"nick": "...", "combo_sn": 20, "ses": 100, "hit_bekleme_sn": 6,
                  "kapali": []}   ("kapali": ["hit","motor"] gibi olay turlerini susturur)
Calistir: pythonw anime_kill.py     Test: python anime_kill.py --test     Sessiz deneme: --izle
"""
import ctypes
import json
import os
import random
import re
import sys
import time
import urllib.request

KLASOR = os.path.dirname(os.path.abspath(__file__))
BASE = "http://127.0.0.1:8111"
CSV = r"C:\steam\steamapps\common\War Thunder\lang\IFN1_99_useroverwrite.csv"
LOG = os.path.join(KLASOR, "anime_kill_log.txt")
IZLE = "--izle" in sys.argv
_mci = ctypes.windll.winmm.mciSendStringW
_sayac = 0
_son_calma = 0.0


def log(s):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + s + "\n")


def ayar_oku():
    a = {"nick": "", "combo_sn": 20, "ses": 100, "hit_bekleme_sn": 6, "kapali": []}
    try:
        with open(os.path.join(KLASOR, "ayar.json"), encoding="utf-8") as f:
            a.update(json.load(f))
    except (OSError, ValueError):
        pass
    return a


def fiiller():
    """(kill fiilleri, vurus fiilleri): Ingilizce varsayilanlar + lang CSV'deki metinler."""
    kill = {"destroyed", "shot down", "has destroyed", "has shot down"}
    hit = {"critically damaged", "set afire", "severely damaged", "has critically damaged", "has set afire"}
    # oyun yeni yazilari yeniden baslatinca yukler; o zamana kadar eski fiiller de tanınsın (yedek\*.csv)
    yedek = os.path.join(KLASOR, "yedek")
    dosyalar = [CSV] + ([os.path.join(yedek, x) for x in os.listdir(yedek) if x.endswith(".csv")] if os.path.isdir(yedek) else [])
    for yol in dosyalar:
      try:
        with open(yol, encoding="utf-8-sig") as f:
            for satir in f:
                k, _, v = satir.strip().partition(";")
                v = v.strip()
                if not v:
                    continue
                if k.startswith("NET_UNIT_KILLED"):
                    kill.add(v)
                elif k.startswith(("NET_UNIT_CRITICAL_HIT", "NET_UNIT_SEVERE_DAMAGE")):
                    hit.add(v)
      except OSError:
        pass
    srt = lambda s: "|".join(re.escape(x) for x in sorted(s, key=len, reverse=True))
    return srt(kill), srt(hit)


def desenler(nick):
    k, h = fiiller()
    n = re.escape(nick) if nick != "*" else r"\S+"
    bas = r"^(?:\S+\s+)?" + n + r"\s+\([^)]*\)\s+"           # saldiran = sen
    return {
        "kill": re.compile(bas + r"(?:" + k + r")\s", re.I),
        "hit": re.compile(bas + r"(?:" + h + r")\s", re.I),
        "olum": re.compile(r"\)\s+(?:" + k + r")\s+(?:\S+\s+)?" + n + r"\s+\(", re.I),  # kurban = sen
        "kaza": re.compile(bas + r"(?:has crashed|crashed|has been wrecked|wrecked)", re.I),
        # asist icin kurban adi: senin hasar verdigin hedef / herhangi birinin oldurdugu hedef
        "hit_kurban": re.compile(bas + r"(?:" + h + r")\s+(.+?)\s*$", re.I),
        "kill_kurban": re.compile(r"\)\s+(?:" + k + r")\s+(.+?)\s*$", re.I),
        # oyunun kendi asist odulleri: 'nick (Arac) has achieved "Supporting Fire x1"' / "Teamwork: x1"
        "asist_odul": re.compile(bas + r'has achieved\s+"(?:Supporting Fire|Teamwork)', re.I),
    }


def klipler(tur):
    d = os.path.join(KLASOR, "sesler", tur)
    try:
        return [os.path.join(d, x) for x in os.listdir(d) if x.lower().endswith((".wav", ".mp3"))]
    except OSError:
        return []


def cal(tur, a, zorla=False):
    global _sayac, _son_calma
    if tur in a.get("kapali", []):
        return False
    if not zorla and time.time() - _son_calma < 1.2:
        return False
    liste = klipler(tur) or (klipler("kill") if tur == "combo" else [])
    if not liste:
        return False
    _son_calma = time.time()
    if IZLE:
        log(f"[izle] {tur} calardi")
        return True
    yol = random.choice(liste)
    _sayac += 1
    ad = f"ak{_sayac}"
    _mci(f"close ak{_sayac - 3}", None, 0, None)
    if _mci(f'open "{yol}" alias {ad}', None, 0, None) == 0:
        _mci(f"setaudio {ad} volume to {max(0, min(100, int(a['ses']))) * 10}", None, 0, None)
        _mci(f"play {ad}", None, 0, None)
        buf = ctypes.create_unicode_buffer(32)
        _mci(f"set {ad} time format milliseconds", None, 0, None)
        _mci(f"status {ad} length", buf, 32, None)
        try:
            uzunluk = int(buf.value) / 1000.0
        except ValueError:
            uzunluk = 1.5
        oyunu_kis(uzunluk + 0.3, float(a.get("oyun_kis", 0.35)))
        log(f"{tur}: {os.path.basename(yol)}")
    return True


# --- oyun sesini kisma (ducking): anime ses calarken aces.exe'nin sesi gecici olarak azalir
try:
    import site
    if site.getusersitepackages() not in sys.path:  # -I modunda kullanici paketleri kapali
        sys.path.append(site.getusersitepackages())
    from pycaw.pycaw import AudioUtilities
except Exception:
    AudioUtilities = None
DUCK_DOSYA = os.path.join(KLASOR, "duck_orijinal.json")
_duck = {"oturumlar": None, "bitis": 0.0}


def _oyun_oturumlari():
    if not AudioUtilities:
        return []
    try:
        return [s for s in AudioUtilities.GetAllSessions() if s.Process and s.Process.name().lower() == "aces.exe"]
    except Exception:
        return []


def oyunu_kis(sure, seviye):
    if seviye >= 1:
        return
    if _duck["oturumlar"] is None:
        ots = _oyun_oturumlari()
        if not ots:
            return
        orj = [o.SimpleAudioVolume.GetMasterVolume() for o in ots]
        _duck["oturumlar"] = list(zip(ots, orj))
        with open(DUCK_DOSYA, "w") as f:
            json.dump(orj, f)
        for o, v in _duck["oturumlar"]:
            o.SimpleAudioVolume.SetMasterVolume(max(0.0, v * seviye), None)
    _duck["bitis"] = max(_duck["bitis"], time.time() + sure)


def oyunu_ac(zorla=False):
    if _duck["oturumlar"] is not None and (zorla or time.time() >= _duck["bitis"]):
        for o, v in _duck["oturumlar"]:
            try:
                o.SimpleAudioVolume.SetMasterVolume(v, None)
            except Exception:
                pass
        _duck["oturumlar"] = None
        try:
            os.remove(DUCK_DOSYA)
        except OSError:
            pass


def onceki_kismayi_geri_al():
    """Script kisma sirasinda kapandiysa oyunun sesini eski haline getir."""
    try:
        with open(DUCK_DOSYA) as f:
            orj = json.load(f)
        for o, v in zip(_oyun_oturumlari(), orj):
            o.SimpleAudioVolume.SetMasterVolume(v, None)
        os.remove(DUCK_DOSYA)
    except Exception:
        pass


class _PE(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_ulong), ("cntUsage", ctypes.c_ulong), ("th32ProcessID", ctypes.c_ulong),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", ctypes.c_ulong), ("cntThreads", ctypes.c_ulong),
                ("th32ParentProcessID", ctypes.c_ulong), ("pcPriClassBase", ctypes.c_long), ("dwFlags", ctypes.c_ulong),
                ("szExeFile", ctypes.c_wchar * 260)]


def oyun_acik():
    """aces.exe calisiyor mu? (process listesi, ag/HTTP yok; cok ucuz)"""
    k32 = ctypes.windll.kernel32
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if snap == -1:
        return True
    pe = _PE(); pe.dwSize = ctypes.sizeof(_PE)
    try:
        ok = k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            if pe.szExeFile.lower() == "aces.exe":
                return True
            ok = k32.Process32NextW(snap, ctypes.byref(pe))
        return False
    finally:
        k32.CloseHandle(snap)


def bildirim(metin):
    """Kucuk Windows balonu (gizli PowerShell)."""
    import subprocess
    ps = ("Add-Type -AssemblyName System.Windows.Forms;$n=New-Object System.Windows.Forms.NotifyIcon;"
          "$n.Icon=[System.Drawing.SystemIcons]::Information;$n.Visible=$true;"
          f"$n.ShowBalloonTip(3000,'WT Anime Kill','{metin}','Info');Start-Sleep 4;$n.Dispose()")
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                         creationflags=0x08000000)
    except Exception:
        pass


def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=1.0) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def rpm_bul(d):
    for k, v in (d or {}).items():
        if "rpm" in k.lower() and isinstance(v, (int, float)):
            return float(v)
    return None


def main():
    if "--test" in sys.argv:
        a = ayar_oku()
        for t in ("motor", "hit", "kill", "combo", "olum"):
            if cal(t, a, zorla=True):
                for _ in range(30):
                    time.sleep(0.1); oyunu_ac()
        oyunu_ac(zorla=True)
        return
    onceki_kismayi_geri_al()
    log("basladi" + (" (izle)" if IZLE else ""))
    son_id, son_kill, seri, son_hit = None, 0.0, 0, 0.0
    hasarli = {}  # kurban -> senin hasar verdigin zaman (asist tespiti)
    ayar_zamani, kontrol_zamani = 0, time.time()
    eski_valid, eski_tip, rpm_dusuk_bas, son_motor = None, None, None, 0.0
    aktif = False
    while True:
        # War Thunder yoksa uyku modu: sadece 5 sn'de bir process listesine bakar
        if not oyun_acik():
            if aktif:
                aktif = False
                oyunu_ac(zorla=True)
                son_id, eski_valid = None, None
                log("War Thunder kapandi -> uyku")
                bildirim("War Thunder kapandi, anime destek sesi uykuda")
            time.sleep(5)
            continue
        if not aktif:
            aktif = True
            log("War Thunder acildi -> aktif")
            bildirim("War Thunder acildi, anime destek sesi aktif")
        if time.time() - ayar_zamani > 30:
            a = ayar_oku()
            if IZLE:
                a["nick"] = "*"
            rx = desenler(a["nick"]) if a["nick"] else None
            ayar_zamani = time.time()
        try:
            d = fetch(f"/hudmsg?lastEvt=0&lastDmg={son_id or 0}")
            ind = fetch("/indicators")
        except Exception:
            son_id, eski_valid = None, None
            oyunu_ac(zorla=True)
            time.sleep(3)
            continue

        oyunu_ac()  # kisma suresi dolduysa oyunun sesini geri ac
        # --- motor: savasa dogma / motoru yeniden calistirma
        simdi = time.time()
        valid = bool(ind.get("valid"))
        tip = ind.get("type")
        rpm = rpm_bul(ind) if valid else None
        if valid and eski_valid is not None and (not eski_valid or tip != eski_tip) and simdi - son_motor > 20:
            if cal("motor", a):
                son_motor = simdi
                log(f"motor (dogus): {tip}")
        if rpm is not None:
            if rpm < 50:
                rpm_dusuk_bas = rpm_dusuk_bas or simdi
            else:
                if rpm_dusuk_bas and simdi - rpm_dusuk_bas > 2 and rpm > 200 and simdi - son_motor > 10:
                    if cal("motor", a):
                        son_motor = simdi
                        log(f"motor (yeniden calisti): rpm {rpm:.0f}")
                rpm_dusuk_bas = None
        eski_valid, eski_tip = valid, tip

        # --- hudmsg: kill / combo / hit / olum
        msjlar = d.get("damage", []) or []
        if son_id is None:
            son_id = max([m.get("id", 0) for m in msjlar] or [0])
            time.sleep(0.5)
            continue
        if not msjlar and simdi - kontrol_zamani > 15:
            kontrol_zamani = simdi
            try:
                tum = fetch("/hudmsg?lastEvt=0&lastDmg=0").get("damage", []) or []
                if tum and max(m.get("id", 0) for m in tum) < son_id:
                    son_id = max(m.get("id", 0) for m in tum)
            except Exception:
                pass
        olay = None  # bu turdaki en onemli olay: olum > kill/combo > asist > hit
        for k_ in [k_ for k_, t_ in hasarli.items() if simdi - t_ > 90]:
            del hasarli[k_]
        for m in sorted(msjlar, key=lambda m: m.get("id", 0)):
            if m.get("id", 0) <= son_id:
                continue
            son_id = m["id"]
            msg = m.get("msg", "")
            if not rx:
                continue
            hm = rx["hit_kurban"].search(msg)
            if hm:
                hasarli[hm.group(1)] = simdi
            km = rx["kill_kurban"].search(msg)
            if rx["olum"].search(msg) or rx["kaza"].search(msg):
                olay = ("olum", msg)
            elif rx["kill"].search(msg) and (not olay or olay[0] != "olum"):
                seri = seri + 1 if simdi - son_kill <= a["combo_sn"] else 1
                son_kill = simdi
                if km:
                    hasarli.pop(km.group(1), None)
                olay = ("combo" if seri >= 2 else "kill", msg)
            elif km and km.group(1) in hasarli and (not olay or olay[0] == "hit"):
                del hasarli[km.group(1)]  # senin hasar verdigin hedefi baskasi bitirdi
                olay = ("asist", msg)
            elif rx["asist_odul"].search(msg) and (not olay or olay[0] == "hit") and simdi - son_kill > 3:
                olay = ("asist", msg)  # oyun asisti odulle bildirdi (kendi kill'inde degil)
            elif rx["hit"].search(msg) and not olay:
                olay = ("hit", msg)
        if olay:
            tur, msg = olay
            if tur == "hit" and (simdi - son_hit < a["hit_bekleme_sn"] or simdi - son_kill < 3):
                pass
            else:
                if cal(tur, a, zorla=(tur in ("olum", "kill", "combo", "asist"))):
                    if tur == "hit":
                        son_hit = simdi
                    log(f"{tur}{f' (seri {seri})' if tur in ('kill','combo') else ''}: {msg}")
        time.sleep(0.4)


if __name__ == "__main__":
    main()
