# Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-15
# RE Village icin girdi + telemetri yardimcisi (yalnizca offline tek oyunculu).
# Kullanim:
#   kontrol.py key NAME [ms]            tus bas (scan code)
#   kontrol.py hold "W SHIFT" ms        birden cok tusu birlikte basili tut
#   kontrol.py look DX DY [adim]        fareyi goreli kaydir (kamera)
#   kontrol.py click [left|right] [ms]  fare tusu
#   kontrol.py tel                      telemetriyi ozetle
#   kontrol.py turnto X Z               kamerayi dunya noktasina (X,Z) dondur (kapali dongu)
import ctypes, json, math, os, sys, time
from ctypes import wintypes

TEL = os.environ.get("REV_TELEMETRY", r"C:\Program Files (x86)\Steam\steamapps\common\Resident Evil Village BIOHAZARD VILLAGE\reframework\data\claude_telemetri.json")

user32 = ctypes.WinDLL("user32", use_last_error=True)
user32.SetProcessDPIAware()
ULONG_PTR = ctypes.c_size_t

class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]
class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]
class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]

SC = {"ESC": 0x01, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "Q": 0x10, "W": 0x11, "E": 0x12, "R": 0x13,
      "T": 0x14, "TAB": 0x0F, "ENTER": 0x1C, "CTRL": 0x1D, "A": 0x1E, "S": 0x1F, "D": 0x20, "F": 0x21,
      "G": 0x22, "SHIFT": 0x2A, "Z": 0x2C, "X": 0x2D, "C": 0x2E, "V": 0x2F, "B": 0x30, "M": 0x32,
      "SPACE": 0x39, "ALT": 0x38, "F1": 0x3B,
      # genisletilmis tuslar
      "INSERT": 0xE052, "UP": 0xE048, "DOWN": 0xE050, "LEFT": 0xE04B, "RIGHT": 0xE04D, "DEL": 0xE053}

def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))

def _kin(name, up):
    sc = SC[name.upper()]
    flags = 0x0008 | (0x0002 if up else 0)
    if sc > 0xFF:
        flags |= 0x0001
        sc &= 0xFF
    i = INPUT(type=1); i.u.ki = KEYBDINPUT(0, sc, flags, 0, 0)
    return i

def key_down(n): _send(_kin(n, False))
def key_up(n): _send(_kin(n, True))

def key(n, ms=60):
    key_down(n); time.sleep(ms / 1000); key_up(n)

def hold(names, ms):
    for n in names: key_down(n)
    time.sleep(ms / 1000)
    for n in reversed(names): key_up(n)

def mouse(flags, dx=0, dy=0, data=0):
    i = INPUT(type=0); i.u.mi = MOUSEINPUT(dx, dy, data, flags, 0, 0); _send(i)

def look(dx, dy, steps=10):
    for k in range(steps):
        mouse(0x0001, int(dx / steps), int(dy / steps)); time.sleep(0.01)

def click(btn="left", ms=60):
    d, u = (0x0002, 0x0004) if btn == "left" else (0x0008, 0x0010)
    mouse(d); time.sleep(ms / 1000); mouse(u)

def tel():
    for _ in range(10):
        try:
            with open(TEL, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            time.sleep(0.03)
    return None

def yaw_of(v):
    return math.degrees(math.atan2(v[0], v[2]))

def summary(d):
    if not d: return "telemetri yok"
    p = d.get("player") or {}; c = d.get("camera") or {}
    out = [f"event={d.get('event')} hp={p.get('hp')}/{p.get('maxhp')} pos={fmt(p.get('pos'))}"]
    if c.get("fwd"):
        f = c["fwd"]; out.append(f"kamera bakis yaw={yaw_of([-f[0], 0, -f[2]]):.0f} pitch={math.degrees(math.asin(max(-1,min(1,-f[1])))):.0f}")
    pp = p.get("pos")
    for e in (d.get("enemies") or []):
        dist = math.dist(pp, e["pos"]) if pp and e.get("pos") else -1
        out.append(f"  dusman {e.get('name')} hp={e.get('hp')}/{e.get('maxhp')} mesafe={dist:.1f} pos={fmt(e.get('pos'))}")
    return "\n".join(out)

def fmt(v): return "-" if not v else "(" + ", ".join(f"{x:.1f}" for x in v) + ")"

def turnto(x, z, tol=3.0, gain=4.0, tries=40):
    for _ in range(tries):
        d = tel()
        if not d or not d["camera"].get("fwd"): return "telemetri yok"
        c = d["camera"]; f = c["fwd"]; pos = c["pos"]
        cur = yaw_of([-f[0], 0, -f[2]])
        want = yaw_of([x - pos[0], 0, z - pos[2]])
        err = (want - cur + 180) % 360 - 180
        if abs(err) < tol: return f"hedefe dondu, hata {err:.1f} derece"
        look(int(max(-400, min(400, -err * gain))), 0, 4)
        time.sleep(0.12)
    return f"tam donemedi, hata {err:.1f}"

def goto(x, z, stop=1.5, maxsec=25):
    """Kapali dongu: hedefe don, kisa yuru, ilerlemeyi olc. Takilirsa durur."""
    t0 = time.time(); stuck = 0; last = None
    while time.time() - t0 < maxsec:
        d = tel()
        if not d or not d["player"].get("pos"): return "telemetri yok"
        p = d["player"]["pos"]
        dist = math.hypot(x - p[0], z - p[2])
        if dist < stop: return f"vardim, mesafe {dist:.1f} m"
        if last is not None and math.hypot(p[0] - last[0], p[2] - last[2]) < 0.15:
            stuck += 1
            if stuck >= 3: return f"takildim, kalan mesafe {dist:.1f} m, konum {fmt(p)}"
            hold(["A" if stuck % 2 else "D"], 400)  # engelden kaymayi dene
        else:
            stuck = 0
        last = p
        turnto(x, z, tol=6, tries=8)
        hold(["W"], int(min(900, 250 + dist * 250)))
    return "sure doldu"

DATA = TEL.rsplit("\\", 1)[0]
CAL = __file__.rsplit("\\", 1)[0] + "\\kalibrasyon.json"

def cam_yaw(d):
    f = d["camera"]["fwd"]; return yaw_of([-f[0], 0, -f[2]])

def angdiff(a, b): return (a - b + 180) % 360 - 180

def counts_per_deg():
    try:
        with open(CAL) as f: return json.load(f)["cpd"]
    except Exception: return None

def calibrate():
    """Fare sayimi -> derece oranini olc (dogru yonu de isaretiyle)."""
    a = tel(); y0 = cam_yaw(a)
    look(600, 0, 3); time.sleep(0.25)
    b = tel(); y1 = cam_yaw(b)
    dy = angdiff(y1, y0)
    look(-600, 0, 3); time.sleep(0.15)
    if abs(dy) < 0.5: return "kalibrasyon basarisiz (kamera donmedi)"
    cpd = 600 / dy   # isaretli: + ise sag hareket yaw'i arttirir
    with open(CAL, "w") as f: json.dump({"cpd": cpd}, f)
    return f"1 derece = {cpd:.2f} fare sayimi"

def turnfast(x, z, tol=2.0):
    """Tek hamlede don, en fazla 2 duzeltme."""
    cpd = counts_per_deg()
    if cpd is None: calibrate(); cpd = counts_per_deg()
    for _ in range(3):
        d = tel(); pos = d["camera"]["pos"]
        err = angdiff(yaw_of([x - pos[0], 0, z - pos[2]]), cam_yaw(d))
        if abs(err) < tol: return f"dondu, hata {err:.1f}"
        look(int(err * cpd), 0, 2); time.sleep(0.12)
    return f"dondu, hata {err:.1f}"

def drive(x, z, stop=0.8, maxsec=20):
    """W basili tutup yururken surekli yon duzelt (dur-don-yuru yok)."""
    cpd = counts_per_deg()
    if cpd is None: calibrate(); cpd = counts_per_deg()
    turnfast(x, z, tol=8)
    key_down("W"); t0 = time.time(); hist = []
    try:
        while time.time() - t0 < maxsec:
            d = tel(); p = d["player"]["pos"]
            dist = math.hypot(x - p[0], z - p[2])
            if dist < stop: return f"vardim ({dist:.1f} m)"
            err = angdiff(yaw_of([x - p[0], 0, z - p[2]]), cam_yaw(d))
            if abs(err) > 1.5: mouse(0x0001, int(max(-300, min(300, err * cpd * 0.6))), 0)
            hist.append((time.time(), p))
            old = [h for h in hist if time.time() - h[0] > 1.0]
            if old and math.hypot(p[0] - old[-1][1][0], p[2] - old[-1][1][2]) < 0.2:
                return f"takildim, kalan {dist:.1f} m, konum {fmt(p)}"
            time.sleep(0.05)
    finally:
        key_up("W")
    return "sure doldu"

def seek(x, z, stop=1.0, maxsec=90):
    """drive + takilinca: geri cekil, yana kay (sag/sol sirayla, buyuyen), tekrar dene."""
    t0 = time.time(); attempt = 0; log = []
    while time.time() - t0 < maxsec:
        r = drive(x, z, stop, maxsec=15)
        if r.startswith("vardim"): log.append(r); return "; ".join(log[-4:])
        attempt += 1
        side = "D" if attempt % 2 else "A"
        hold(["S"], 500)
        hold([side], 600 + 300 * ((attempt + 1) // 2))
        log.append(f"deneme {attempt}: {side} yonune kaydim")
    d = tel(); p = d["player"]["pos"]
    return f"ulasamadim, kalan {math.hypot(x-p[0], z-p[2]):.1f} m; " + "; ".join(log[-4:])

def route(points, stop=0.6):
    out = []
    for (x, z) in points:
        r = drive(x, z, stop); out.append(f"({x},{z}) {r}")
        if r.startswith("takildim"): break
    return "\n".join(out)

def scan(radius=12, filt=None, mx=300, wait=5):
    cid = int(time.time() * 1000) % 1000000000
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "scan", "radius": radius, "filter": filt, "max": mx}, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_tarama.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid: return r
        except Exception:
            pass
        time.sleep(0.2)
    return None

def tp(x, y, z, wait=4):
    cid = int(time.time() * 1000) % 1000000000
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "tp", "x": x, "y": y, "z": z}, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_tp.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid:
                time.sleep(0.5); p = tel()["player"]["pos"]
                return f"{r} -> yeni konum {fmt(p)}"
        except Exception:
            pass
        time.sleep(0.2)
    return "tp cevabi yok"

def navpath(x, y, z, wait=5):
    cid = int(time.time() * 1000) % 1000000000
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "path", "x": x, "y": y, "z": z}, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_path.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid: return r
        except Exception:
            pass
        time.sleep(0.2)
    return None

def navgo(x, y, z, stop=1.5):
    """Oyunun navmesh rotasini al, noktalari tek tek sur; takilirsa kalan rotayi yeniden sor."""
    log = []
    for attempt in range(3):
        r = navpath(x, y, z)
        if not r or not r.get("ok"):
            return f"rota yok: {r and (r.get('log'), r.get('err'))}"
        pts = r["points"]; log.append(f"rota {len(pts)} nokta")
        stuck = False
        for p in pts[1:] if len(pts) > 1 else pts:
            res = drive(p[0], p[2], 0.7, maxsec=12)
            if res.startswith("takildim"):
                hold(["S"], 400); stuck = True; log.append("takildim, yeniden rota"); break
        d = tel()["player"]["pos"]
        if math.hypot(x - d[0], z - d[2]) < stop: return "vardim; " + "; ".join(log)
        if not stuck: break
    d = tel()["player"]["pos"]
    return f"kalan {math.hypot(x-d[0], z-d[2]):.1f} m; " + "; ".join(log)

def lidar(n=24, mx=15, h=1.0, wait=5, ground=True):
    cid = int(time.time() * 1000) % 1000000000
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "lidar", "n": n, "max": mx, "h": h, "ground": ground}, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_lidar.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid: return r
        except Exception:
            pass
        time.sleep(0.2)
    return None

BLOCKED = []   # (yon, x, z): lidarin acik gordugu ama yurunemeyen yonler

def walk_tag(g):
    """Zemin orneklerinden (1/2/3 m) yurunebilirlik: DIK (duvar/yokus), UCURUM, ok."""
    if not g: return "?"
    prev = 0.0
    for step, y in enumerate(g, 1):
        if y <= -98: return "UCURUM"
        if y - prev > 0.8: return "DIK"
        if prev - y > 1.5: return "UCURUM"
        prev = y
    return "ok"

def lidargo(x, z, stop=1.5, maxsec=90):
    """Lidar ile yerel planlama: hedefe yakin VE acik yonu sec, kisa yuru, tekrarla."""
    t0 = time.time(); log = []; last = None
    while time.time() - t0 < maxsec:
        p = tel()["player"]["pos"]
        dist = math.hypot(x - p[0], z - p[2])
        if dist < stop: return f"vardim ({dist:.1f} m); " + " ".join(log[-6:])
        r = lidar(n=24, mx=12)
        if not r or not r.get("rays"): return "lidar yok"
        rays = r["rays"]; n = len(rays)
        goal = math.degrees(math.atan2(x - p[0], z - p[2])) % 360
        best, bs = None, -1e9
        for i, d in enumerate(rays):
            ang = i * 360 / n
            # yon serbest olmali; komsu isinlar da genis olsun (kapi araligi)
            free = min(d, rays[(i - 1) % n], rays[(i + 1) % n])
            if free < 1.2: continue
            gr = r.get("ground") or []
            if i < len(gr) and walk_tag(gr[i]) != "ok": continue   # dik yokus / ucurum
            if any(abs((i * 360 / n - bd + 180) % 360 - 180) < 20 and math.hypot(p[0]-bx, p[2]-bz) < 1.5 for bd, bx, bz in BLOCKED): continue
            dev = abs((ang - goal + 180) % 360 - 180)
            score = min(free, dist + 1) * 1.0 - dev * 0.06
            if last is not None and abs((ang - last + 180) % 360 - 180) > 150: score -= 3  # geri donmeyi cezalandir
            if score > bs: bs, best = score, (ang, free)
        if best is None: hold(["S"], 500); log.append("her yer kapali, geri"); continue
        ang, free = best; last = ang
        tx = p[0] + 10 * math.sin(math.radians(ang)); tz = p[2] + 10 * math.cos(math.radians(ang))
        turnfast(tx, tz, tol=6)
        hold(["W"], int(min(1600, 350 * min(free, dist))))
        q = tel()["player"]["pos"]
        if math.hypot(q[0] - p[0], q[2] - p[2]) < 0.3:
            BLOCKED.append((ang, p[0], p[2]))   # gorunmez duvar: lidar acik dedi ama yuruyemedim
            log.append(f"{int(ang)}d GORUNMEZ DUVAR")
        else:
            log.append(f"{int(ang)}d/{free:.0f}m")
    p = tel()["player"]["pos"]
    return f"sure doldu, kalan {math.hypot(x-p[0], z-p[2]):.1f} m; " + " ".join(log[-6:])

# ---------------------------------------------------------------------------
# Izgara harita + A* (gece nobeti, 16 Kas 2026)
# Oyundan 0.5 m hucreli yukseklik + engel haritasi alinir, kalici dunya haritasina eklenir
# (harita.json), A* ile rota cizilir, W basili tutulup rota uzerinde ileri bakis noktasina dumen kirilir.
# Yuruyulen hucreler "kesin yurunur" (kirinti izi), takilinan kenarlar "kapali" isaretlenir.
import heapq, os
MAP = __file__.rsplit("\\", 1)[0] + "\\harita.json"
CELL = 0.5
SPRINT = True          # duz giderken SHIFT ile kos
DANGER_R = 6.0         # canli dusman bu mesafeye girerse gridgo durur
DROP_MAX = 1.7         # asagi atlama (tek yon)
STEP_MAX = 0.55        # komsu hucre arasi en fazla yukseklik farki (m)

class Harita:
    def __init__(self):
        self.h = {}        # (ix,iz) -> mutlak yukseklik
        self.blk = set()   # kapali kenarlar: ((ix,iz),(jx,jz)) sirali cift
        self.walked = set()
        self.void = set()   # tarandi ama zemin yok (ucurum / geometri ici)
        self.bad = set()    # deneyimle ogrenilen: burada takildim (tarama bunu silmez)
        self.crouch = set() # sadece egilerek gecilen kenarlar (tel, alcak engel)
        self.load()
    def load(self):
        try:
            with open(MAP, encoding="utf-8") as f: d = json.load(f)
            self.h = {tuple(map(int, k.split(","))): v for k, v in d["h"].items()}
            self.blk = {tuple(sorted((tuple(a), tuple(b)))) for a, b in d["blk"]}
            self.walked = {tuple(c) for c in d.get("walked", [])}
            self.void = {tuple(c) for c in d.get("void", [])}
            self.bad = {tuple(c) for c in d.get("bad", [])}
            self.crouch = {tuple(sorted((tuple(a), tuple(b)))) for a, b in d.get("crouch", [])}
        except Exception:
            pass
    def save(self):
        with open(MAP, "w", encoding="utf-8") as f:
            json.dump({"h": {f"{k[0]},{k[1]}": round(v, 2) for k, v in self.h.items()},
                       "blk": [list(e) for e in self.blk], "walked": [list(c) for c in self.walked], "void": [list(c) for c in self.void], "bad": [list(c) for c in self.bad], "crouch": [list(e) for e in self.crouch]}, f)
    @staticmethod
    def edge(a, b): return tuple(sorted((a, b)))
    def merge(self, g):
        n, cell, py = g["n"], g["cell"], g["py"]
        bx, bz = round(g["x0"] / cell), round(g["z0"] / cell)
        for iz in range(n):
            for ix in range(n):
                i = iz * n + ix
                c = (bx + ix, bz + iz)
                hv = g["h"][i]
                if g.get("ny") and hv > -98 and g["ny"][i] < 55: hv = -99   # cok dik yuzey: durulamaz
                if hv <= -98:
                    if c not in self.walked: self.h.pop(c, None); self.void.add(c)
                    continue
                self.void.discard(c)
                self.h[c] = py + hv
                for flag, nb, inside in ((g["be"][i], (c[0] + 1, c[1]), ix < n - 1), (g["bn"][i], (c[0], c[1] + 1), iz < n - 1)):
                    if not inside: continue   # tarama sinirinin disi: bilinmiyor, kapali sayma
                    e = self.edge(c, nb)
                    self.crouch.discard(e)
                    if flag == 2: self.crouch.add(e); self.blk.discard(e)
                    elif flag and not (c in self.walked and nb in self.walked): self.blk.add(e)
                    else: self.blk.discard(e)
    def clear_self(self, px, py, pz, r=1.0):
        """Isinlar Ethan'in kendi govdesine carpar: etrafindaki hucreleri zemin say, kenarlarini ac."""
        c0 = (round(px / CELL), round(pz / CELL)); k = int(r / CELL) + 1
        for dx in range(-k, k + 1):
            for dz in range(-k, k + 1):
                c = (c0[0] + dx, c0[1] + dz)
                if math.hypot(c[0] * CELL - px, c[1] * CELL - pz) > r: continue
                if c not in self.h or self.h[c] > py + 0.6: self.h[c] = py   # sadece govde vurusu duzelt
                self.void.discard(c)
                # kenarlari ACMA: takilan Ethan hep duvarin dibinde durur, acarsak gercek duvari sileriz
        self.walked.add(c0)
    def passable(self, a, b):
        if (a in self.walked and b in self.walked and abs(a[0] - b[0]) <= 1 and abs(a[1] - b[1]) <= 1
                and self.h.get(b, 0) - self.h.get(a, 0) <= STEP_MAX):
            return True   # kirinti izi: Ethan ikisinde de durdu; ama atladigi yerden geri tirmanamaz (yonlu)
        if a in self.void or b in self.void: return False
        if a in self.bad or b in self.bad: return False
        if self.edge(a, b) in self.blk: return False
        if a not in self.h or b not in self.h: return True   # bilinmeyen: iyimser, acik say
        dh = self.h[b] - self.h[a]   # yonlu: a -> b
        if dh > STEP_MAX or (-dh > DROP_MAX and not (a in self.walked and b in self.walked)): return False
        if a[0] != b[0] and a[1] != b[1]:   # capraz: iki dik yol da acik olmali
            c1, c2 = (b[0], a[1]), (a[0], b[1])
            return self.passable(a, c1) and self.passable(c1, b) and self.passable(a, c2) and self.passable(c2, b)
        return self.edge(a, b) not in self.blk
    def diag_crouch(self, a, b):
        c1, c2 = (b[0], a[1]), (a[0], b[1])
        return any(e in self.crouch for e in (self.edge(a, c1), self.edge(c1, b), self.edge(a, c2), self.edge(c2, b)))
    def crouch_on(self, a, b):
        return self.edge(a, b) in self.crouch or (a[0] != b[0] and a[1] != b[1] and self.diag_crouch(a, b))
    def wallnear(self, c):
        return sum(1 for d in ((1,0),(-1,0),(0,1),(0,-1)) if not self.passable(c, (c[0]+d[0], c[1]+d[1])))
    def astar(self, start, goal_xz):
        gx, gz = goal_xz[0] / CELL, goal_xz[1] / CELL
        hfun = lambda c: math.hypot(c[0] - gx, c[1] - gz)
        openq = [(hfun(start), 0.0, start)]; came = {start: None}; cost = {start: 0.0}
        best = start; n = 0
        while openq and n < 80000:
            _, g, c = heapq.heappop(openq); n += 1
            if g > cost.get(c, 1e18): continue
            if hfun(c) < hfun(best): best = c
            if hfun(c) < 2.0: best = c; break
            for d in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                nb = (c[0] + d[0], c[1] + d[1])
                if not self.passable(c, nb): continue
                ng = g + (1.5 if self.edge(c, nb) in self.crouch or (d[0] and d[1] and self.diag_crouch(c, nb)) else 0) + math.hypot(*d) * (1.0 if nb in self.h else 1.4) + 0.6 * self.wallnear(nb) - (0.45 * math.hypot(*d) if nb in self.walked else 0)
                if ng < cost.get(nb, 1e18):
                    cost[nb] = ng; came[nb] = c
                    heapq.heappush(openq, (ng + hfun(nb), ng, nb))
        path = []; c = best
        while c is not None: path.append(c); c = came[c]
        return path[::-1], hfun(best) * CELL

def cellof(p): return (round(p[0] / CELL), round(p[2] / CELL))

GAME_HWND = None
def game_ok():
    """Oyun on planda ve akiyor mu? (oyuncu guncelleme sayaci artiyor mu)"""
    global GAME_HWND
    if GAME_HWND is None: GAME_HWND = user32.FindWindowW(None, "Resident Evil Village")
    if user32.GetForegroundWindow() != GAME_HWND: return "odak kayip"
    a = (tel() or {}).get("plu"); time.sleep(0.25); b = (tel() or {}).get("plu")
    if a is not None and a == b: return "oyun duraklamis"
    return None

def unpause():
    """Odak kaybindan dolayi duraklama: one getir, ESC ile menuyu kapat, dogrula."""
    if not focus_game(): return False
    if game_ok() == "oyun duraklamis":
        key("ESC"); time.sleep(1.2)
    return game_ok() is None

def grid(half=10, wait=12, filt="cc", sphere=False, tries=3):   # kure: tetik hacimlerine carpiyor, kullanma
    for _ in range(tries):   # komut dosyasi yazilirken okunursa komut kaybolabiliyor: yeniden gonder
        r = _grid_once(half, wait, filt, sphere)
        if r: return r
    return None

def _grid_once(half, wait, filt, sphere):
    p = tel()["player"]["pos"]
    cid = int(time.time() * 1000) % 1000000000
    cx, cz = round(p[0] / CELL) * CELL, round(p[2] / CELL) * CELL   # dunya izgarasina hizali
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "grid", "half": half, "cell": CELL, "cx": cx, "cz": cz, "per": 25, "filter": filt, "sphere": sphere}, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_grid.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid:
                r["sure"] = round(time.time() - t0, 1); return r
        except Exception:
            pass
        time.sleep(0.25)
    return None

def follow(M, path, maxsec=14, rescan_after=8.5):
    """Rota uzerinde W basili, 1.5 m ileri bakis noktasina dumen. Doner: (durum, son_konum)."""
    cpd = counts_per_deg()
    if cpd is None: calibrate(); cpd = counts_per_deg()
    known = []
    for c in path:
        if c not in M.h: break
        known.append(c)
    pts = [(c[0] * CELL, c[1] * CELL) for c in known]
    if len(pts) < 2: return "bos", None
    turnfast(pts[min(3, len(pts) - 1)][0], pts[min(3, len(pts) - 1)][1], tol=10)
    cidx = [i for i in range(len(known) - 1) if M.crouch_on(known[i], known[i + 1])]
    plu_last, plu_t = None, time.time(); wiggles = 0; running = False
    crouched = False
    key_down("W"); t0 = time.time(); hist = []; start = tel()["player"]["pos"]; k = 0
    try:
        while time.time() - t0 < maxsec:
            d = tel(); p = d["player"]["pos"]
            # guvenlik: odak gitti ya da oyun durakladi -> hemen birak
            if user32.GetForegroundWindow() != user32.FindWindowW(None, "Resident Evil Village"): return "DUR: odak kayip", p
            if d.get("plu") != plu_last: plu_last, plu_t = d.get("plu"), time.time()
            elif time.time() - plu_t > 0.6: return "DUR: oyun duraklamis", p
            for e in d.get("enemies") or []:   # canli dusman yakinda: yurumeyi kes, karar ana oturumun
                if (e.get("hp") or 0) > 0 and e.get("pos") and math.dist(p, e["pos"]) < DANGER_R:
                    return f"DUR: dusman {e.get('name')} {math.dist(p, e['pos']):.1f} m", p
            c = cellof(p)
            if c in M.h: M.walked.add(c)
            # rotada en yakin noktayi bul, 1.5 m ilerisine bak
            k = min(range(k, len(pts)), key=lambda i: math.hypot(pts[i][0] - p[0], pts[i][1] - p[2]))
            j = k
            while j < len(pts) - 1 and math.hypot(pts[j][0] - p[0], pts[j][1] - p[2]) < 1.0: j += 1
            tx, tz = pts[j]
            if j == len(pts) - 1 and math.hypot(tx - p[0], tz - p[2]) < 0.5: return "rota bitti", p
            near = any(-4 <= i - k <= 3 for i in cidx)   # tel/alcak engel yakininda egil
            if near != crouched:
                key("C"); crouched = near; hist = []
            if math.hypot(p[0] - start[0], p[2] - start[2]) > rescan_after and not crouched: return "yeniden tara", p
            err = angdiff(yaw_of([tx - p[0], 0, tz - p[2]]), cam_yaw(d))
            want_run = SPRINT and not crouched and abs(err) < 25
            if want_run != running:
                (key_down if want_run else key_up)("SHIFT"); running = want_run
            if abs(err) > 60:   # keskin donus: dur, don, devam
                key_up("W"); turnfast(tx, tz, tol=8); key_down("W")
            elif abs(err) > 1.5:
                mouse(0x0001, int(max(-300, min(300, err * cpd * 0.6))), 0)
            hist.append((time.time(), p))
            old = [h for h in hist if time.time() - h[0] > 0.9]
            if old and math.hypot(p[0] - old[-1][1][0], p[2] - old[-1][1][2]) < 0.2 and not crouched:
                # once egilmeyi dene (tel, alcak dal): 1.3 sn egilerek it
                key("C"); time.sleep(1.3); q = tel()["player"]["pos"]
                if math.hypot(q[0] - p[0], q[2] - p[2]) > 0.4:
                    time.sleep(1.2); key("C"); hist = []
                    M.crouch.update(M.edge(c, cellof(q)) for _ in [0] if cellof(q) != c)
                    continue
                key("C"); hist = []
                # kipirdan: geri cekil, sirayla sola/saga kayarak ilerle (kok, kaya kenari)
                if wiggles < 4:
                    wiggles += 1
                    key_up("W"); hold(["S"], 300)
                    hold(["W", "A" if wiggles % 2 else "D"], 450 + 150 * wiggles)
                    key_down("W"); hist = []
                    continue
                # takildim: bakis yonunde onumdeki kucuk duvar parcasini "kotu hucre" yap
                yaw = math.radians(cam_yaw(d)); fx, fz = math.sin(yaw), math.cos(yaw)
                for ahead in (0.5, 0.9):
                    for lat in (-0.5, 0.0, 0.5):
                        bx = p[0] + fx * ahead - fz * lat; bz = p[2] + fz * ahead + fx * lat
                        b = cellof((bx, 0, bz))
                        if b != c and b not in M.walked: M.bad.add(b)
                return "takildim", p
            time.sleep(0.05)
    finally:
        key_up("W"); key_up("SHIFT")
        if crouched: key("C")
    return "sure", tel()["player"]["pos"]

def gridgo(x, z, stop=1.5, maxsec=120, half=12):
    """Harita tabanli gezinme: tara -> birlestir -> A* -> takip -> tekrar."""
    M = Harita(); t0 = time.time(); log = []; scans = 0; stucks = 0
    try:
        while time.time() - t0 < maxsec:
            p = tel()["player"]["pos"]
            if math.hypot(x - p[0], z - p[2]) < stop:
                return f"vardim ({time.time()-t0:.0f} sn, {scans} tarama, {stucks} takilma); " + " | ".join(log[-6:])
            g = grid(half); scans += 1
            if not g or g.get("err"): return f"grid hatasi: {g and g.get('err')}"
            M.merge(g); M.clear_self(g["px"], g["py"], g["pz"])
            start = cellof(p)
            if start not in M.h: M.h[start] = p[1]
            M.walked.add(start)
            path, rest = M.astar(start, (x, z))
            if M.bad and not any(c not in M.h for c in path) and rest > stop + 1:
                # cikmaz: ogrenilen kotu hucreler yolu kapatmis olabilir, unut ve tekrar dene
                M.bad = {b for b in M.bad if math.hypot(b[0] - start[0], b[1] - start[1]) * CELL < 3.0}
                path, rest = M.astar(start, (x, z)); log.append("uzak kotu hucreler unutuldu")
            log.append(f"tara {g['sure']}sn rota {len(path)} hucre, kalan {rest:.1f}m")
            if len(path) < 2:
                hold(["S"], 400); hold(["A" if scans % 2 else "D"], 500); log.append("rota yok, kaydim"); continue
            r, q = follow(M, path)
            log.append(r)
            if r.startswith("DUR: dusman"): return f"DURDURULDU ({r}); " + " | ".join(log[-6:])
            if r.startswith("DUR"):
                if unpause(): log.append("devam ettirildi"); continue
                return f"DURDURULDU ({r}); " + " | ".join(log[-6:])
            if r == "takildim":
                stucks += 1; hold(["S"], 350)
            if r == "rota bitti" and rest > stop and len(path) < 4:
                log.append("harita sinirinda ilerleme yok"); hold(["A" if scans % 2 else "D"], 500)
    finally:
        M.save()
    p = tel()["player"]["pos"]
    return f"sure doldu, kalan {math.hypot(x-p[0], z-p[2]):.1f} m; " + " | ".join(log[-8:])

def grid_send(half=12, filt="cc"):
    """Izgara taramasini baslat, beklemeden kimligini dondur (akgo yururken tarar)."""
    p = tel()["player"]["pos"]
    cid = int(time.time() * 1000) % 1000000000
    cx, cz = round(p[0] / CELL) * CELL, round(p[2] / CELL) * CELL
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "grid", "half": half, "cell": CELL, "cx": cx, "cz": cz, "per": 25, "filter": filt, "sphere": False}, f)
    return cid

def grid_poll(cid):
    try:
        with open(DATA + "\\claude_grid.json", "r", encoding="utf-8") as f:
            r = json.load(f)
        if r.get("id") == cid: return r
    except Exception:
        pass
    return None

def hile(**ac):
    """Lua hilelerini ac/kapat: hile(god=True, onehit=True). Script sifirlaninca kapanirlar, yeniden cagir."""
    for ad, deger in ac.items():
        cid = int(time.time() * 1000) % 1000000000
        with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
            json.dump({"id": cid, "cmd": ad, "value": deger}, f)
        time.sleep(0.5)   # Lua komut dosyasini 10 karede bir okur
    return ac

def speed(v=None, wait=3):
    """Oyun hizi (via.Application GlobalSpeed). v=None sadece okur. 1.0 normal."""
    cid = int(time.time() * 1000) % 1000000000
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "speed", "value": v}, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_speed.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid: return r
        except Exception:
            pass
        time.sleep(0.1)
    return None

def akgo(x, z, stop=1.5, maxsec=150, half=12):
    """Akan gezinme: W hic birakilmaz; tarama yururken arka planda yapilir, rota yolda degisir."""
    M = Harita(); t0 = time.time(); log = []; scans = 0; stucks = 0
    cpd = counts_per_deg()
    if cpd is None: calibrate(); cpd = counts_per_deg()
    g = grid(half)
    if not g or g.get("err"): return f"grid hatasi: {g and g.get('err')}"
    M.merge(g); M.clear_self(g["px"], g["py"], g["pz"]); scans += 1

    def plan(p):
        start = cellof(p)
        if start not in M.h: M.h[start] = p[1]
        M.walked.add(start)
        path, rest = M.astar(start, (x, z))
        if M.bad and rest > stop + 1:
            M.bad = {b for b in M.bad if math.hypot(b[0] - start[0], b[1] - start[1]) * CELL < 3.0}
            path, rest = M.astar(start, (x, z))
        known = []
        for c in path:
            if c not in M.h: break
            known.append(c)
        cidx = {i for i in range(len(known) - 1) if M.crouch_on(known[i], known[i + 1])}
        return [(c[0] * CELL, c[1] * CELL) for c in known], cidx, rest

    p = tel()["player"]["pos"]
    pts, cidx, rest = plan(p)
    if len(pts) >= 2: turnfast(pts[min(3, len(pts) - 1)][0], pts[min(3, len(pts) - 1)][1], tol=12)
    pending = None; pend_t = 0; last_scan = p; k = 0
    plu_last, plu_t = None, time.time(); running = False; crouched = False; hist = []; wiggles = 0
    best_d, best_t = math.hypot(x - p[0], z - p[2]), time.time(); doors_tried = set()
    key_down("W")
    try:
        while time.time() - t0 < maxsec:
            d = tel(); p = d["player"]["pos"]
            if user32.GetForegroundWindow() != user32.FindWindowW(None, "Resident Evil Village"):
                key_up("W"); key_up("SHIFT"); running = False
                if not focus_game(): return "DUR: odak kayip; " + " | ".join(log[-5:])
                key_down("W"); continue
            if d.get("plu") != plu_last: plu_last, plu_t = d.get("plu"), time.time()
            elif time.time() - plu_t > 0.6:
                key_up("W"); key_up("SHIFT"); running = False
                if not unpause(): return "DUR: oyun duraklamis; " + " | ".join(log[-5:])
                plu_t = time.time(); key_down("W"); continue
            for e in d.get("enemies") or []:
                if (e.get("hp") or 0) > 0 and e.get("pos") and math.dist(p, e["pos"]) < DANGER_R:
                    return f"DURDURULDU (dusman {e.get('name')} {math.dist(p, e['pos']):.1f} m); " + " | ".join(log[-5:])
            if math.hypot(x - p[0], z - p[2]) < stop:
                return f"vardim ({time.time()-t0:.0f} sn, {scans} tarama, {stucks} takilma); " + " | ".join(log[-5:])
            c = cellof(p)
            if c in M.h: M.walked.add(c)
            # rota noktasi
            if len(pts) >= 2:
                k = min(range(min(k, len(pts) - 1), len(pts)), key=lambda i: math.hypot(pts[i][0] - p[0], pts[i][1] - p[2]))
                j = k
                while j < len(pts) - 1 and math.hypot(pts[j][0] - p[0], pts[j][1] - p[2]) < 1.2: j += 1
                tx, tz = pts[j]; left = len(pts) - 1 - k
            else:
                tx, tz = x, z; left = 0
            # arka plan taramasi: yeterince yurudum ya da bilinen rota bitiyor
            if pending is None and (math.hypot(p[0] - last_scan[0], p[2] - last_scan[2]) > half * CELL * 0.4 or left < 6):
                pending = grid_send(half); pend_t = time.time(); last_scan = p
            elif pending is not None:
                g = grid_poll(pending)
                if g:
                    if not g.get("err"):
                        M.merge(g); M.clear_self(g["px"], g["py"], g["pz"]); scans += 1
                        pts, cidx, rest = plan(p); k = 0
                    pending = None
                elif time.time() - pend_t > 4: pending = None
            near = any(-4 <= i - k <= 3 for i in cidx)
            if near != crouched: key("C"); crouched = near; hist = []
            err = angdiff(yaw_of([tx - p[0], 0, tz - p[2]]), cam_yaw(d))
            want_run = SPRINT and not crouched and abs(err) < 30
            if want_run != running: (key_down if want_run else key_up)("SHIFT"); running = want_run
            if abs(err) > 70:
                key_up("W"); turnfast(tx, tz, tol=10); key_down("W")
            elif abs(err) > 1.5:
                mouse(0x0001, int(max(-400, min(400, err * cpd * 0.7))), 0)
            # ilerleme kesintisi: 12 sn hedefe 0.5 m bile yaklasmadiysa inat etme
            gd = math.hypot(x - p[0], z - p[2])
            if gd < best_d - 0.5: best_d, best_t = gd, time.time()
            elif time.time() - best_t > 12:
                return f"ilerleme yok ({gd:.1f} m kaldi, {time.time()-t0:.0f} sn) | " + " | ".join(log[-5:])
            hist.append((time.time(), p))
            hist = [h for h in hist if time.time() - h[0] < 3]
            old = [h for h in hist if time.time() - h[0] > 1.0]
            if old and math.hypot(p[0] - old[-1][1][0], p[2] - old[-1][1][2]) < 0.2:
                hist = []
                # kapali kapi mi? yakindaki kapi etkilesimine don, F ile ac
                dr = scan(2.2, "Interact")
                kap = [i2 for i2 in (dr.get("items") or [] if dr else [])
                       if i2["n"] in ("InteractFront", "InteractBehind", "InteractEvent")
                       and (round(i2["p"][0], 1), round(i2["p"][2], 1)) not in doors_tried]
                if kap:
                    dd = min(kap, key=lambda i2: i2["d"]); doors_tried.add((round(dd["p"][0], 1), round(dd["p"][2], 1)))
                    key_up("W"); key_up("SHIFT"); running = False
                    aim(*dd["p"]); key("F"); time.sleep(1.6); log.append(f"kapi acildi @{dd['p'][0]:.0f},{dd['p'][2]:.0f}")
                    key_down("W"); continue
                if not crouched:   # once egilerek it
                    key("C"); time.sleep(1.0); q = tel()["player"]["pos"]; key("C")
                    if math.hypot(q[0] - p[0], q[2] - p[2]) > 0.4: continue
                if wiggles < 3:
                    wiggles += 1; key_up("W"); hold(["S"], 300)
                    hold(["W", "A" if wiggles % 2 else "D"], 450 + 150 * wiggles); key_down("W"); continue
                stucks += 1; wiggles = 0; log.append("takildim")
                yaw = math.radians(cam_yaw(d)); fx, fz = math.sin(yaw), math.cos(yaw)
                for ahead in (0.5, 0.9):
                    for lat in (-0.5, 0.0, 0.5):
                        b = cellof((p[0] + fx * ahead - fz * lat, 0, p[2] + fz * ahead + fx * lat))
                        if b != c and b not in M.walked: M.bad.add(b)
                key_up("W"); hold(["S"], 350); pts, cidx, rest = plan(tel()["player"]["pos"]); k = 0; key_down("W")
            time.sleep(0.04)
    finally:
        key_up("W"); key_up("SHIFT")
        if crouched: key("C")
        M.save()
    p = tel()["player"]["pos"]
    return f"sure doldu, kalan {math.hypot(x-p[0], z-p[2]):.1f} m; " + " | ".join(log[-6:])

def navpath(x, y, z, start=None, wait=4):
    """Oyunun kendi navigasyon agindan (via.navigation NavigationSurface.queryPathSync) yol iste. Doner: nokta listesi ya da None."""
    cid = int(time.time() * 1000) % 1000000000
    cmd = {"id": cid, "cmd": "path", "x": x, "y": y, "z": z}
    if start: cmd.update(sx=start[0], sy=start[1], sz=start[2])
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump(cmd, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_path.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid: return r.get("points") or None
        except Exception:
            pass
        time.sleep(0.1)
    return None

def yolgo(x, z, y=None, stop=1.2, maxsec=150):
    """Navmesh gezinme: oyunun yol bulucusundan rota al, W birakmadan takip et; takilinca/6 sn'de bir yeniden sor.
    Kapilari F ile acar; canli dusman yaklasirsa durur. Ag yol vermezse akgo'ya duser."""
    t0 = time.time(); log = []; stucks = 0
    cpd = counts_per_deg()
    if cpd is None: calibrate(); cpd = counts_per_deg()
    p = tel()["player"]["pos"]
    if y is None: y = p[1]
    pts = navpath(x, y, z)
    if not pts: return "nav yolu yok -> akgo: " + akgo(x, z, stop=stop, maxsec=maxsec)
    log.append(f"nav {len(pts)} nokta")
    k = 0; q_t = time.time(); running = False; hist = []; doors_tried = set(); wiggles = 0
    plu_last, plu_t = None, time.time()
    key_down("W")
    try:
        while time.time() - t0 < maxsec:
            d = tel(); p = d["player"]["pos"]
            if user32.GetForegroundWindow() != user32.FindWindowW(None, "Resident Evil Village"):
                key_up("W"); key_up("SHIFT"); running = False
                if not focus_game(): return "DUR: odak kayip | " + " | ".join(log[-5:])
                key_down("W"); continue
            if d.get("plu") != plu_last: plu_last, plu_t = d.get("plu"), time.time()
            elif time.time() - plu_t > 0.6:
                key_up("W"); key_up("SHIFT"); running = False
                if not unpause(): return "DUR: oyun duraklamis | " + " | ".join(log[-5:])
                plu_t = time.time(); key_down("W"); continue
            for e in d.get("enemies") or []:
                if (e.get("hp") or 0) > 0 and e.get("pos") and math.dist(p, e["pos"]) < DANGER_R:
                    return f"DURDURULDU (dusman {e.get('name')} {math.dist(p, e['pos']):.1f} m) | " + " | ".join(log[-5:])
            if math.hypot(x - p[0], z - p[2]) < stop:
                return f"vardim ({time.time()-t0:.0f} sn, {stucks} takilma) | " + " | ".join(log[-5:])
            if time.time() - q_t > 6:   # periyodik yeniden sorgu (kapi acildi, engel kalkti...)
                n2 = navpath(x, y, z); q_t = time.time()
                if n2: pts, k = n2, 0
            k = min(range(min(k, len(pts) - 1), len(pts)), key=lambda i: math.hypot(pts[i][0] - p[0], pts[i][2] - p[2]))
            j = k
            while j < len(pts) - 1 and math.hypot(pts[j][0] - p[0], pts[j][2] - p[2]) < 1.2: j += 1
            tx, tz = pts[j][0], pts[j][2]
            err = angdiff(yaw_of([tx - p[0], 0, tz - p[2]]), cam_yaw(d))
            want_run = SPRINT and abs(err) < 30
            if want_run != running: (key_down if want_run else key_up)("SHIFT"); running = want_run
            if abs(err) > 70:
                key_up("W"); turnfast(tx, tz, tol=10); key_down("W")
            elif abs(err) > 1.5:
                mouse(0x0001, int(max(-400, min(400, err * cpd * 0.7))), 0)
            hist.append((time.time(), p)); hist = [h for h in hist if time.time() - h[0] < 3]
            old = [h for h in hist if time.time() - h[0] > 1.0]
            if old and math.hypot(p[0] - old[-1][1][0], p[2] - old[-1][1][2]) < 0.2:
                hist = []
                dr = scan(2.2, "Interact")
                kap = [i2 for i2 in (dr.get("items") or [] if dr else [])
                       if i2["n"] in ("InteractFront", "InteractBehind", "InteractEvent")
                       and (round(i2["p"][0], 1), round(i2["p"][2], 1)) not in doors_tried]
                if kap:
                    dd = min(kap, key=lambda i2: i2["d"]); doors_tried.add((round(dd["p"][0], 1), round(dd["p"][2], 1)))
                    key_up("W"); key_up("SHIFT"); running = False
                    aim(*dd["p"]); key("F"); time.sleep(1.6); log.append("kapi acildi")
                    q_t = 0; key_down("W"); continue
                if wiggles < 3:
                    wiggles += 1; key_up("W"); hold(["S"], 300)
                    hold(["W", "A" if wiggles % 2 else "D"], 450 + 150 * wiggles); key_down("W"); q_t = 0; continue
                stucks += 1; wiggles = 0
                if stucks >= 3: return f"takildim (3 kez) | " + " | ".join(log[-5:])
            time.sleep(0.04)
    finally:
        key_up("W"); key_up("SHIFT")
    p = tel()["player"]["pos"]
    return f"sure doldu, kalan {math.hypot(x-p[0], z-p[2]):.1f} m | " + " | ".join(log[-5:])

def mapascii(half=10):
    """Haritayi ASCII ciz: @ Ethan, # kapali/engel, . yurunur, ~ yuruyulmus, ' ' bilinmiyor."""
    M = Harita(); p = tel()["player"]["pos"]; c0 = cellof(p); n = int(half / CELL)
    rows = []
    for dz in range(n, -n - 1, -1):
        row = ""
        for dx in range(-n, n + 1):
            c = (c0[0] + dx, c0[1] + dz)
            if c == c0: row += "@"
            elif c not in M.h: row += " "
            elif c in M.walked: row += "~"
            elif M.wallnear(c) >= 3: row += "#"
            elif M.wallnear(c) >= 1: row += "+"
            else: row += "."
        rows.append(row)
    return "\n".join(rows)

def probe(types, wait=5, detail=None):
    cid = int(time.time() * 1000) % 1000000000
    with open(DATA + "\\claude_komut.json", "w", encoding="utf-8") as f:
        json.dump({"id": cid, "cmd": "probe", "types": types, "detail": detail}, f)
    t0 = time.time()
    while time.time() - t0 < wait:
        try:
            with open(DATA + "\\claude_probe.json", "r", encoding="utf-8") as f:
                r = json.load(f)
            if r.get("id") == cid: return r
        except Exception:
            pass
        time.sleep(0.2)
    return None

def cam_pitch(d):
    f = d["camera"]["fwd"]; return math.degrees(math.asin(max(-1, min(1, -f[1]))))

def calibrate_v():
    """Dikey fare sayimi -> derece (pitch). kalibrasyon.json'a cpd_v olarak eklenir."""
    a = tel(); p0 = cam_pitch(a)
    look(0, 300, 3); time.sleep(0.25)
    b = tel(); p1 = cam_pitch(b)
    look(0, -300, 3); time.sleep(0.15)
    dp = p1 - p0
    if abs(dp) < 0.5: return None
    try:
        with open(CAL) as f: c = json.load(f)
    except Exception: c = {}
    c["cpd_v"] = 300 / dp
    with open(CAL, "w") as f: json.dump(c, f)
    return c["cpd_v"]

def aim(x, y, z, tol=2.0):
    """Kamerayi dunya noktasina (yaw + pitch) cevir. Etkilesim istemi icin."""
    turnfast(x, z, tol=tol)
    try:
        with open(CAL) as f: cv = json.load(f).get("cpd_v")
    except Exception: cv = None
    if cv is None: cv = calibrate_v()
    if cv is None: return "pitch kalibrasyonu basarisiz"
    for _ in range(3):
        d = tel(); c = d["camera"]["pos"]
        want = math.degrees(math.atan2(y - c[1], math.hypot(x - c[0], z - c[2])))
        err = want - cam_pitch(d)
        if abs(err) < tol: return f"nisan alindi (pitch hata {err:.1f})"
        look(0, int(err * cv), 2); time.sleep(0.15)
    return f"nisan: pitch hata {err:.1f}"

def interact(x, y, z, press=False, stop=1.1):
    """Nesneye git (akgo: kapilari acar, 12 sn ilerleme yoksa birakir), nisan al; press=True ise F'ye bas."""
    p = tel()["player"]["pos"]
    r = akgo(x, z, stop=stop, maxsec=40) if math.hypot(x - p[0], z - p[2]) > stop else "zaten yakinim"
    a = aim(x, y, z)
    if not press: return f"{r.split(';')[0]} | {a} | F basilmadi"
    p0 = tel()["player"]["pos"]; key("F"); time.sleep(2.5)
    p1 = tel()["player"]["pos"]
    return f"{r.split(';')[0]} | {a} | F basildi, konum degisimi {math.dist(p0, p1):.1f} m"

SC["P"] = 0x19

def atla():
    """Ara sahneyi atla: P (duraklat -> 'Skip' secili) + F."""
    focus_game(); key("P", 120); time.sleep(0.8); key("F"); time.sleep(1.0)

def sahne_bekle(maxsec=40):
    """F'den sonra: kamera/konum kendiliginden degisiyorsa ara sahne var; durulana kadar bekle. Doner: sahne suresi (sn)."""
    def snap():
        d = tel(); return d["player"]["pos"], cam_yaw(d), d.get("plu")
    p0, y0, _ = snap(); time.sleep(1.2); p1, y1, _ = snap()
    if math.dist(p0, p1) < 0.15 and abs(angdiff(y1, y0)) < 2: return 0.0
    t0 = time.time(); calm = 0
    while time.time() - t0 < maxsec:
        time.sleep(0.5); p2, y2, _ = snap()
        calm = calm + 1 if (math.dist(p1, p2) < 0.05 and abs(angdiff(y2, y1)) < 0.5) else 0
        p1, y1 = p2, y2
        if calm >= 4: break
    return round(time.time() - t0 + 1.2, 1)

def kesif(radius=20, maxsec=240, atla=("InteractBehind",)):
    """Otopilot: yakindaki Interact* noktalarina en yakindan baslayarak git (akgo), nisan al, F, sahneyi bekle, kaydet.
    Canli dusman yaklasirsa durur. Ayni noktayi iki kez denemez."""
    t0 = time.time(); done = set(); log = []
    while time.time() - t0 < maxsec:
        d = tel(); p = d["player"]["pos"]
        for e in d.get("enemies") or []:
            if (e.get("hp") or 0) > 0 and e.get("pos") and math.dist(p, e["pos"]) < DANGER_R:
                return f"DUR: dusman {e.get('name')} {math.dist(p, e['pos']):.1f} m | " + " | ".join(log[-8:])
        r = scan(radius, "interact")
        if not r: log.append("tarama yok"); continue
        cand = []
        for it in r["items"]:
            if not it["n"].startswith("Interact") or it["n"] in atla: continue
            key_ = (round(it["p"][0], 1), round(it["p"][2], 1))
            if key_ in done: continue
            if abs(it["p"][1] - p[1]) > 3.0: continue   # baska kat
            cand.append((it["d"], key_, it))
        if not cand: return f"bitti ({time.time()-t0:.0f} sn) | " + " | ".join(log[-10:])
        _, key_, it = min(cand, key=lambda c: c[0]); done.add(key_)
        x, y, z = it["p"]
        if math.hypot(x - p[0], z - p[2]) > 1.3: akgo(x, z, stop=1.0, maxsec=25)
        aim(x, y, z)
        q0 = tel()["player"]["pos"]; key("F"); s = sahne_bekle()
        q1 = tel()["player"]["pos"]
        log.append(f"{it['n']}@{key_[0]},{key_[1]} sahne {s}s kayma {math.dist(q0, q1):.1f}m")
    return f"sure doldu | " + " | ".join(log[-10:])

def topla(radius=15, maxsec=150):
    """Otomatik ganimet: InteractItemGet (al), InteractDrawer (ac -> icindekini al), ItemBox sandik (bicakla kir).
    Ayni noktayi iki kez denemez; baska kattakileri atlar; canli dusman yaklasirsa durur."""
    t0 = time.time(); done = set(); log = []; alinan = 0
    def kind(n):
        if n == "InteractItemGet": return "al"
        if n == "InteractDrawer": return "cekmece"
        if "ItemBox" in n and n.startswith("PropsSpawnInfo"): return "sandik"
        return None
    while time.time() - t0 < maxsec:
        d = tel(); p = d["player"]["pos"]
        for e in d.get("enemies") or []:
            if (e.get("hp") or 0) > 0 and e.get("pos") and math.dist(p, e["pos"]) < DANGER_R:
                return f"DUR: dusman {e.get('name')} | alinan {alinan} | " + " | ".join(log[-8:])
        r = scan(radius, None, mx=4000)
        if not r: continue
        cand = []
        for it in r.get("items") or []:
            k_ = kind(it["n"])
            if not k_: continue
            key_ = (k_, round(it["p"][0], 1), round(it["p"][2], 1))
            if key_ in done or abs(it["p"][1] - p[1]) > 2.5: continue
            cand.append((it["d"], key_, it))
        if not cand: return f"bitti ({time.time()-t0:.0f} sn) | alinan {alinan} | " + " | ".join(log[-10:])
        _, key_, it = min(cand, key=lambda c: c[0]); done.add(key_)
        x, y, z = it["p"]; k_ = key_[0]
        if math.hypot(x - p[0], z - p[2]) > 1.2: akgo(x, z, stop=0.9, maxsec=20)
        if k_ == "sandik":
            aim(x, y + 0.4, z)
            for _ in range(4): click("left"); time.sleep(0.7)
            log.append(f"sandik@{x:.0f},{z:.0f}")
            continue
        aim(x, y, z); key("F"); time.sleep(1.3)
        if k_ == "al":
            r2 = scan(1.5, "InteractItemGet")
            if r2 and any(math.dist(i2["p"], it["p"]) < 0.2 for i2 in (r2.get("items") or [])):
                key("F"); time.sleep(1.2)   # inceleme ekrani / onay
            alinan += 1; log.append(f"al@{x:.0f},{z:.0f}")
        else:
            log.append(f"cekmece@{x:.0f},{z:.0f}")
    return f"sure doldu | alinan {alinan} | " + " | ".join(log[-10:])

def savas(sure=60, maxd=14.0, sarjor=10, sakin=8):
    """Dovus dongusu: en yakin hareketli dusmanin (em*) kafasina nisan al, ates et; sarjor bitince R.
    Kurt adamlarin cani okunmuyor: 4 sn kipirdamayan dusman olu/yerde sayilir. 'sakin' sn hic hedef yoksa biter."""
    t0 = time.time(); atis = 0; son_hedef = time.time(); izler = {}; olu = set(); log = []
    nisan = False
    try:
        while time.time() - t0 < sure:
            d = tel(); p = d["player"]["pos"]; now = time.time()
            if d["player"].get("hp", 1) <= 0: return "ETHAN OLDU"
            hedefler = []
            for e in d.get("enemies") or []:
                # sadece kurt adam/insan dusmanlar (em1xxx); kargalar vb. icin mermi harcama
                if not e.get("pos") or not str(e.get("name", "")).startswith("em1"): continue
                if e.get("hp") is not None and e["hp"] <= 0: continue
                nm = e.get("name") + f"@{e['pos'][0]:.0f},{e['pos'][2]:.0f}"
                key_ = id(e)
                # hareket takibi: isim + kabaca konumla eslestir
                kk = e.get("name")
                ip = izler.get(kk)
                if ip is None or math.dist(ip[0], e["pos"]) > 0.15: izler[kk] = (e["pos"], now)
                durgun = now - izler[kk][1] > 4.0
                dist = math.dist(p, e["pos"])
                dy = e["pos"][1] - p[1]
                # catidaki/alt kattaki dusmana duvar-tavan icinden ates etme (16 Kas: 65 mermi tavana gitti)
                if dist <= maxd and not durgun and -2.2 < dy < 1.8: hedefler.append((dist, e))
            if not hedefler:
                if nisan: mouse(0x0010); nisan = False
                if now - son_hedef > sakin: return f"sakin ({atis} atis, {now-t0:.0f} sn) | " + " | ".join(log[-5:])
                time.sleep(0.2); continue
            son_hedef = now
            dist, e = min(hedefler, key=lambda h: h[0])
            if not nisan: mouse(0x0008); nisan = True; time.sleep(0.25)
            h = e.get("head") or [e["pos"][0], e["pos"][1] + 1.55, e["pos"][2]]
            aim(h[0], h[1], h[2], tol=1.5)
            click("left"); atis += 1; time.sleep(0.4)
            if atis % sarjor == 0:
                mouse(0x0010); nisan = False; key("R"); time.sleep(2.0); log.append(f"sarjor ({atis})")
    finally:
        if nisan: mouse(0x0010)
    return f"sure doldu ({atis} atis) | " + " | ".join(log[-5:])

def shoot(shots=1, maxd=25.0):
    """TEST EDILMEDI (16 Kas: yakinda dusman yoktu). En yakin canli dusmanin kafasina nisan al, sag tik basili, sol tik ates."""
    d = tel(); p = d["player"]["pos"]
    live = [e for e in (d.get("enemies") or []) if (e.get("hp") or 0) > 0 and e.get("pos")]
    if not live: return "canli dusman yok"
    e = min(live, key=lambda e: math.dist(p, e["pos"]))
    dist = math.dist(p, e["pos"])
    if dist > maxd: return f"en yakin dusman {dist:.0f} m, cok uzak"
    mouse(0x0008)   # sag tus basili: nisan modu
    try:
        time.sleep(0.35)
        for _ in range(shots):
            d = tel(); e2 = next((x for x in d.get("enemies") or [] if x.get("name") == e.get("name")), e)
            h = e2.get("head") or [e2["pos"][0], e2["pos"][1] + 1.6, e2["pos"][2]]
            aim(h[0], h[1], h[2], tol=1.0)
            click("left"); time.sleep(0.6)
    finally:
        mouse(0x0010)
    d = tel(); e3 = next((x for x in d.get("enemies") or [] if x.get("name") == e.get("name")), {})
    return f"{e.get('name')} {dist:.1f} m, {shots} atis, can {e.get('hp')} -> {e3.get('hp')}"

def focus_game():
    """Tus/fare gondermeden once oyunu one getir (baska pencereye tus kacmasin). Basarisizsa False."""
    h = user32.FindWindowW(None, "Resident Evil Village")
    if not h: return False
    if user32.GetForegroundWindow() == h: return True
    user32.keybd_event(0x12, 0, 0, 0); user32.keybd_event(0x12, 0, 2, 0)   # ALT: on plan kilidini ac
    user32.ShowWindow(h, 9); user32.SetForegroundWindow(h); time.sleep(0.3)
    if user32.GetForegroundWindow() == h: return True
    import subprocess, os   # yedek: ekran.ps1 focus (PowerShell'den on plana alma calisiyor)
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                    os.path.expanduser(r"~\.claude\araclar\ekran.ps1"), "focus", "Resident Evil Village"],
                   capture_output=True, timeout=15)
    time.sleep(0.3)
    return user32.GetForegroundWindow() == h

INPUT_CMDS = {"savas", "yolgo", "akgo", "kesif", "topla", "key", "hold", "look", "click", "turnto", "goto", "cal", "seek", "turn", "drive", "route",
              "lidargo", "navgo", "gridgo", "reset", "aim", "interact", "ates"}

def boot():
    """Oyunu baslat -> REFramework menusunu kapat -> Continue -> son kaydi yukle -> yukleme ekranini gec."""
    import os
    os.startfile("steam://rungameid/1196590")
    t0 = time.time()
    while not user32.FindWindowW(None, "Resident Evil Village"):
        if time.time() - t0 > 120: return "pencere acilmadi"
        time.sleep(2)
    time.sleep(32)
    seq = [("INSERT", 1.5), ("F", 6), ("F", 3), ("UP", 0.5), ("F", 32), ("F", 7)]
    for k_, w in seq:
        if not focus_game(): return "odak alinamadi"
        key(k_); time.sleep(w)
    d = tel()
    return summary(d)

if __name__ == "__main__":
    a = sys.argv[1:]
    cmd = a[0]
    if cmd == "boot": print(boot()); sys.exit(0)
    if cmd in INPUT_CMDS and not focus_game():
        print("HATA: oyun penceresi one gelmedi, girdi gonderilmedi"); sys.exit(2)
    if cmd == "key": key(a[1], int(a[2]) if len(a) > 2 else 60)
    elif cmd == "hold": hold(a[1].split(), int(a[2]))
    elif cmd == "look": look(int(a[1]), int(a[2]), int(a[3]) if len(a) > 3 else 10)
    elif cmd == "click": click(a[1] if len(a) > 1 else "left", int(a[2]) if len(a) > 2 else 60)
    elif cmd == "tel": print(summary(tel()))
    elif cmd == "turnto": print(turnto(float(a[1]), float(a[2])))
    elif cmd == "scan":
        r = scan(float(a[1]) if len(a) > 1 else 12, a[2] if len(a) > 2 and a[2] != "-" else None)
        if not r: print("tarama cevabi yok")
        else:
            print(f"toplam transform {r.get('total')} | hata {r.get('err')} | {len(r.get('items') or [])} sonuc")
            seen = set()
            for it in r.get("items") or []:
                key = it["n"]
                if key in seen: continue
                seen.add(key)
                print(f"{it['d']:5.1f}m  {it['n']}  {it['p']}")
    elif cmd == "cal": print(calibrate())
    elif cmd == "path":
        r = navpath(float(a[1]), float(a[2]), float(a[3]))
        if not r: print("cevap yok")
        else: print(r.get("ok"), r.get("log"), r.get("err")); [print("  ", fmt(p)) for p in (r.get("points") or [])[:40]]
    elif cmd == "lidar":
        r = lidar()
        if not r: print("cevap yok")
        else:
            print(r.get("log"), r.get("err"))
            rays = r.get("rays") or []; gr = r.get("ground") or []
            for i, d in enumerate(rays):
                g = gr[i] if i < len(gr) else []
                tag = walk_tag(g)
                print(f"  {int(i*360/len(rays)):3d} derece: {d:5.1f} m  zemin {g}  {tag}  " + "#" * int(d))
    elif cmd == "grid":
        r = grid(float(a[1]) if len(a) > 1 else 10, filt=(a[2] if len(a) > 2 and a[2] != '-' else (None if len(a) > 2 else 'cc')), sphere=(len(a) > 3 and a[3] == 'kure'))
        if not r: print("grid cevabi yok")
        else:
            M = Harita(); M.merge(r); M.clear_self(r["px"], r["py"], r["pz"]); M.save()
            print(f"sure {r['sure']} sn, {r['n']}x{r['n']} hucre, hata {r.get('err')} log {r.get('log')}")
            print(mapascii(float(a[1]) if len(a) > 1 else 10))
    elif cmd == "reset":
        # REFramework menusu -> ScriptRunner (acik birakilmis olmali) -> Reset scripts -> menuyu kapat
        key("INSERT"); time.sleep(0.8)
        user32.SetCursorPos(194, 544); time.sleep(0.1); click(); time.sleep(1.5)
        key("INSERT"); time.sleep(0.5); print("scriptler sifirlandi")
    elif cmd == "ates": print(shoot(int(a[1]) if len(a) > 1 else 1))
    elif cmd == "aim": print(aim(float(a[1]), float(a[2]), float(a[3])))
    elif cmd == "interact": print(interact(float(a[1]), float(a[2]), float(a[3]), press=(len(a) > 4 and a[4] == "bas")))
    elif cmd == "map": print(mapascii(float(a[1]) if len(a) > 1 else 10))
    elif cmd == "akgo": print(akgo(float(a[1]), float(a[2]), float(a[3]) if len(a) > 3 else 1.5, maxsec=float(a[4]) if len(a) > 4 else 150))
    elif cmd == "savas": print(savas(float(a[1]) if len(a) > 1 else 60))
    elif cmd == "yolgo": print(yolgo(float(a[1]), float(a[2]), stop=float(a[3]) if len(a) > 3 else 1.2, maxsec=float(a[4]) if len(a) > 4 else 150))
    elif cmd == "topla": print(topla(float(a[1]) if len(a) > 1 else 15, maxsec=float(a[2]) if len(a) > 2 else 150))
    elif cmd == "kesif": print(kesif(float(a[1]) if len(a) > 1 else 20, maxsec=float(a[2]) if len(a) > 2 else 240))
    elif cmd == "hiz": print(speed(float(a[1]) if len(a) > 1 else None))
    elif cmd == "gridgo": print(gridgo(float(a[1]), float(a[2]), float(a[3]) if len(a) > 3 else 1.5, maxsec=float(a[4]) if len(a) > 4 else 120))
    elif cmd == "lidargo": print(lidargo(float(a[1]), float(a[2]), float(a[3]) if len(a) > 3 else 1.5))
    elif cmd == "navgo": print(navgo(float(a[1]), float(a[2]), float(a[3])))
    elif cmd == "probe":
        r = probe(a[1].split(","), detail=(a[3] if len(a) > 3 else None))
        for t in (r or {}).get("types", []):
            ms = t["methods"] if isinstance(t["methods"], list) else []
            print(f"{t['name']}: var={t['exists']} singleton={t['singleton']} metot={len(ms)}")
            if len(a) > 2: ms = [m for m in ms if any(w.lower() in m.lower() for w in a[2].split(","))]
            print("   " + ", ".join(ms[:60]))
            if t.get("fields"): print("   alanlar: " + ", ".join(t["fields"][:40]))
    elif cmd == "tp": print(tp(float(a[1]), float(a[2]), float(a[3])))
    elif cmd == "seek": print(seek(float(a[1]), float(a[2]), float(a[3]) if len(a) > 3 else 1.0))
    elif cmd == "turn": print(turnfast(float(a[1]), float(a[2])))
    elif cmd == "drive": print(drive(float(a[1]), float(a[2]), float(a[3]) if len(a) > 3 else 0.8))
    elif cmd == "route":
        pts = [tuple(map(float, s.split(","))) for s in a[1].split(";")]
        print(route(pts))
    elif cmd == "goto": print(goto(float(a[1]), float(a[2]), float(a[3]) if len(a) > 3 else 1.5))
    print("ok")
