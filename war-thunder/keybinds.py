"""Resolve the player's real War Thunder key bindings.

The game stores only the *changes* in Saves/<uid>/production/machine.blk; everything else comes
from a chain of base presets (basePresetPaths) packed inside aces.vromfs.bin. This script follows
that chain using the public datamine mirror (github.com/gszabi99/War-Thunder-Datamine), applies
the local overrides on top and writes KEYBINDS.md + keybinds.json next to this file.

    python keybinds.py            # all aircraft-relevant bindings
    python keybinds.py --all      # every binding
"""
import glob, json, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "_preset_cache")
RAW = "https://raw.githubusercontent.com/gszabi99/War-Thunder-Datamine/master/aces.vromfs.bin_u/"
SAVES = os.environ.get("WT_SAVES", os.path.expanduser(r"~\Documents\My Games\WarThunder\Saves"))

DIK = {1: "Esc", 2: "1", 3: "2", 4: "3", 5: "4", 6: "5", 7: "6", 8: "7", 9: "8", 10: "9", 11: "0", 12: "-", 13: "=",
       14: "Backspace", 15: "Tab", 16: "Q", 17: "W", 18: "E", 19: "R", 20: "T", 21: "Y", 22: "U", 23: "I", 24: "O",
       25: "P", 26: "[", 27: "]", 28: "Enter", 29: "LCtrl", 30: "A", 31: "S", 32: "D", 33: "F", 34: "G", 35: "H",
       36: "J", 37: "K", 38: "L", 39: ";", 40: "'", 41: "`", 42: "LShift", 43: "\\", 44: "Z", 45: "X", 46: "C",
       47: "V", 48: "B", 49: "N", 50: "M", 51: ",", 52: ".", 53: "/", 54: "RShift", 55: "Num*", 56: "LAlt",
       57: "Space", 58: "CapsLock", 59: "F1", 60: "F2", 61: "F3", 62: "F4", 63: "F5", 64: "F6", 65: "F7", 66: "F8",
       67: "F9", 68: "F10", 69: "NumLock", 70: "ScrollLock", 71: "Num7", 72: "Num8", 73: "Num9", 74: "Num-",
       75: "Num4", 76: "Num5", 77: "Num6", 78: "Num+", 79: "Num1", 80: "Num2", 81: "Num3", 82: "Num0", 83: "Num.",
       87: "F11", 88: "F12", 156: "NumEnter", 157: "RCtrl", 181: "Num/", 183: "PrintScreen", 184: "RAlt",
       199: "Home", 200: "Up", 201: "PgUp", 203: "Left", 205: "Right", 207: "End", 208: "Down", 209: "PgDn",
       210: "Insert", 211: "Delete"}
MOUSE = {0: "LMB", 1: "RMB", 2: "MMB", 3: "Mouse4", 4: "Mouse5", 5: "WheelUp", 6: "WheelDown"}

AIR = re.compile(r"^(ID_(?!(.*_)?(GM|SHIP|HELICOPTER|HUMAN|UAV|TANK|SUBMARINE|SUSPENSION|WALKER|REPLAY|DRONE|UGV|"
                 r"SLAVE|ARTILLERY|VOICE|CREW|TRANS|SUPPORT|REPAIR|RELOAD_USER|AA_COMPLEX|MINE|AUTOTURRET|CONSTRUCTION|"
                 r"TERRAFORM|FOOTBALL|SMOKE_SCREEN|EVENT|TRACKS|STEALTH)(_|$)).*)|"
                 r"^(throttle|elevator|ailerons|rudder|flaps|brake|zoom|camx|camy|trim)", re.I)


def _get_preset(path):
    """path like 'config/hotkeys/hotkey.x.blk' -> parsed JSON (cached)."""
    os.makedirs(CACHE, exist_ok=True)
    name = os.path.basename(path) + "x"
    local = os.path.join(CACHE, name)
    if not os.path.exists(local):
        with urllib.request.urlopen(RAW + path + "x", timeout=20) as r:
            data = r.read()
        with open(local, "wb") as f:
            f.write(data)
    with open(local, encoding="utf-8") as f:
        return json.load(f)


def _as_list(v):
    return v if isinstance(v, list) else [v]


def _parse_local_blk(path):
    """Tiny parser for the text .blk in machine.blk: returns (base_preset, {ID: [binding dicts]})."""
    text = open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r"\n\s{2}controls\{(.*?)\n\s{4}axes\{", text, re.S)
    body = m.group(1) if m else ""
    base = re.search(r'default:t="([^"]+)"', body)
    hk = body.split("hotkeys{", 1)[1] if "hotkeys{" in body else ""
    out = {}
    for name, inner in re.findall(r"\n\s{6}([A-Za-z0-9_]+)\{([^{}]*)\}", hk):
        b = {}
        keys = [int(x) for x in re.findall(r"keyboardKey:i=(\d+)", inner)]
        mb = [int(x) for x in re.findall(r"mouseButton:i=(\d+)", inner)]
        if keys: b["keyboardKey"] = keys
        if mb: b["mouseButton"] = mb
        out.setdefault(name, []).append(b)
    return (base.group(1) if base else None), out


def resolve():
    machine = sorted(glob.glob(os.path.join(SAVES, "*", "production", "machine.blk")), key=os.path.getmtime)
    base, local = (None, {})
    if machine:
        base, local = _parse_local_blk(machine[-1])
    base = base or "config/hotkeys/hotkey.keyboard_shooter_ver3.blk"
    chain, p = [], base
    while p and p not in chain:
        chain.append(p)
        c = _get_preset(p).get("controls", {})
        p = (c.get("basePresetPaths") or {}).get("default")
    hot = {}
    for p in reversed(chain):  # parent first, children override whole entries
        for k, v in (_get_preset(p).get("controls", {}).get("hotkeys") or {}).items():
            hot[k] = _as_list(v)
    for k, v in local.items():
        hot[k] = v
    return chain, hot


def fmt(b):
    if not b:
        return "—"
    parts = [DIK.get(k, f"key{k}") for k in _as_list(b.get("keyboardKey", []))]
    parts += [MOUSE.get(k, f"mouse{k}") for k in _as_list(b.get("mouseButton", []))]
    if "joyButton" in b or "joyButtons" in b:
        parts.append("joy")
    return "+".join(parts) if parts else "—"


def main():
    chain, hot = resolve()
    show_all = "--all" in sys.argv
    rows = []
    for k in sorted(hot):
        if not show_all and not AIR.match(k):
            continue
        combos = [fmt(b) for b in hot[k] if isinstance(b, dict)]
        combos = [c for c in combos if c != "—"]
        if combos:
            rows.append((k, " | ".join(dict.fromkeys(combos))))
    with open(os.path.join(HERE, "keybinds.json"), "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in rows}, f, indent=1, ensure_ascii=False)
    with open(os.path.join(HERE, "KEYBINDS.md"), "w", encoding="utf-8") as f:
        f.write("# War Thunder tuş atamaları (otomatik çıkarıldı)\n\n")
        f.write("Preset zinciri: " + " → ".join(os.path.basename(c) for c in chain) + " + machine.blk\n\n")
        f.write("| Komut | Tuş(lar) |\n|---|---|\n")
        for k, v in rows:
            f.write(f"| `{k}` | {v} |\n")
    print(f"{len(rows)} bindings; chain: {' -> '.join(os.path.basename(c) for c in chain)}")


if __name__ == "__main__":
    main()
