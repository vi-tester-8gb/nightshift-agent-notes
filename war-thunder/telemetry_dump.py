"""Read-only War Thunder telemetry dumper.

Polls the game's local HTTP server (the one its browser map uses) and prints a one-line summary,
optionally logging /state to CSV and new kill-feed lines from /hudmsg. It sends NO input to the game.

    python telemetry_dump.py                 # 2 Hz summary in the console
    python telemetry_dump.py --hz 5 --csv flight.csv
    python telemetry_dump.py --raw state     # print one raw JSON response and exit (state, indicators,
                                             # map_info.json, map_obj.json, hudmsg)

Notes (observed on PC, late 2026):
- Use 127.0.0.1, not localhost: localhost tried IPv6 first and cost ~2 s per request on our machine.
- /state and /indicators have "valid": false when you are not in control of a vehicle.
- Units are part of the key names, e.g. "H, m", "IAS, km/h", "Vy, m/s", "AoA, deg", "throttle 1, %".
- There is no radar altimeter: "H, m" is height above sea level.
- map_obj.json positions are fractions of the map; metres = map_min + fraction * (map_max - map_min),
  with map_min / map_max taken from map_info.json. Heading = atan2(dy, dx) of the player object.
"""
import argparse
import csv
import json
import math
import sys
import time
import urllib.request

BASE = "http://127.0.0.1:8111/"


def get(path, timeout=0.5):
    try:
        with urllib.request.urlopen(BASE + path, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def map_metres(info):
    """Return a function map fraction -> metres, from map_info.json (or None if not in a mission)."""
    if not info or not info.get("valid"):
        return None
    lo = float(info["map_min"][0])
    span = float(info["map_max"][0]) - lo
    return lambda f: lo + f * span


def summary(state, objs, W):
    parts = []
    if state and state.get("valid"):
        parts.append("H {:.0f} m  IAS {:.0f} km/h  Vy {:+.1f} m/s  AoA {:.1f}  thr {:.0f}%".format(
            state.get("H, m", float("nan")), state.get("IAS, km/h", float("nan")),
            state.get("Vy, m/s", float("nan")), state.get("AoA, deg", float("nan")),
            state.get("throttle 1, %", float("nan"))))
    else:
        parts.append("not flying (state.valid = false)")
    if objs and W:
        me = next((o for o in objs if o.get("icon") == "Player"), None)
        if me:
            hdg = (math.degrees(math.atan2(me.get("dy", 0), me.get("dx", 1))) + 360) % 360
            parts.append("pos ({:.0f}, {:.0f}) m  hdg {:.0f}".format(W(me["x"]), W(me["y"]), hdg))
        kinds = {}
        for o in objs:
            kinds[o.get("type", "?")] = kinds.get(o.get("type", "?"), 0) + 1
        parts.append("objects " + ", ".join(f"{k}:{v}" for k, v in sorted(kinds.items())))
    return " | ".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hz", type=float, default=2.0, help="polls per second (default 2)")
    ap.add_argument("--csv", help="append every valid /state sample to this CSV file")
    ap.add_argument("--raw", help="print one raw response for this endpoint and exit")
    a = ap.parse_args()
    # line-buffer the console so output appears immediately even when piped to a file or another tool
    sys.stdout.reconfigure(line_buffering=True)

    if a.raw:
        d = get(a.raw)
        print(json.dumps(d, indent=1, ensure_ascii=False) if d is not None else "no answer (game closed?)")
        return

    writer = None
    fh = None
    last_dmg = 0
    W = None
    print("polling " + BASE + " ... Ctrl+C to stop")
    try:
        while True:
            t0 = time.time()
            state = get("state")
            if W is None:
                W = map_metres(get("map_info.json"))
            objs = get("map_obj.json")
            if state is None:
                print("no answer from the game (is War Thunder running?)")
                W = None
            else:
                print(time.strftime("%H:%M:%S"), summary(state, objs, W))
                if a.csv and state.get("valid"):
                    if writer is None:
                        fh = open(a.csv, "a", newline="", encoding="utf-8")
                        writer = csv.DictWriter(fh, fieldnames=["time"] + list(state.keys()),
                                                extrasaction="ignore")
                        if fh.tell() == 0:
                            writer.writeheader()
                    writer.writerow({"time": round(t0, 2), **state})
                    fh.flush()                 # keep the file usable while the logger is still running
                # kill feed / damage lines: ask only for ids after the last one we saw
                hud = get(f"hudmsg?lastEvt=0&lastDmg={last_dmg}")
                for m in (hud or {}).get("damage", []) or []:
                    last_dmg = max(last_dmg, m.get("id", 0))
                    print("   hud:", m.get("msg", ""))
            time.sleep(max(0.0, 1.0 / a.hz - (time.time() - t0)))
    except KeyboardInterrupt:
        pass
    finally:
        if fh:
            fh.close()


if __name__ == "__main__":
    sys.exit(main())
