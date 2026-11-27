# War Thunder: local telemetry, keybinds, kill sounds

War Thunder runs a small HTTP server while you play, the same one its browser map uses. You can read a lot from it
without touching the game. Everything below was observed on PC in late 2026.

## Telemetry server (`http://127.0.0.1:8111`)

| Endpoint | What we used it for |
|---|---|
| `/state` | Flight model values (speed, altitude, throttle, AoA, G, fuel...). Valid only while you are flying |
| `/indicators` | Cockpit instrument values; the set of keys depends on the aircraft |
| `/map_info.json` | Map size/grid and a `valid` flag. `valid: true` is a reliable "player is in a mission" signal |
| `/map_obj.json` | 2-D positions of map objects: your aircraft, enemy aircraft, ground units, airfields, bombing points |
| `/hudmsg?lastEvt=0&lastDmg=0` | Kill feed and damage messages as text, with ids so you can poll only what is new |

Gotchas:
- **Use `127.0.0.1`, not `localhost`.** On our machine `localhost` tried IPv6 first and every request took ~2 s.
- There is **no radar altimeter** in telemetry. Ground height has to come from somewhere else (we cached runway heights
  per map after one landing).
- `map_obj.json` gives positions only in 2-D. Vertical angle to a target cannot be derived from it alone.
- `/hudmsg` text is localised. If you match on verbs ("shot down", "destroyed"...), read them from the game's language
  CSV instead of hard-coding English.
- Positions in `map_obj.json` are normalised to the map; multiply by the map size from `map_info.json`.

## Files

- **`telemetry_dump.py`**: the smallest useful client. Polls `/state`, `/map_info.json`, `/map_obj.json` and
  `/hudmsg`, prints a one-line summary (height, speed, climb, AoA, throttle, your position/heading in metres, object
  counts) and new kill-feed lines, optionally logs `/state` to CSV. `--raw state` (or any endpoint) prints one raw
  response so you can see the exact key names. Read-only: it sends nothing to the game.
- **`landing_math.py`**: the approach geometry from our offline experiments as plain functions (runway-end choice,
  along/cross-track frame, vector-field course, glide height) plus `--demo`, a point-mass simulation. It sends no input
  anywhere. Demo output: from three different starts (including one on the centreline flying *away* from the runway)
  it reaches the threshold 0.2-1.1 m off the centreline. Writing the demo surfaced one more lesson: when turning back
  towards the runway, **latch the turn direction**; re-deciding it every tick made an aircraft sitting exactly on the
  centreline flip left/right forever.
- **`keybinds.py`**: parses the game's control config from your saves folder and writes a readable list
  (`KEYBINDS.md` / `keybinds.json`). Set `WT_SAVES` if your saves are not under `~\Documents\My Games\WarThunder\Saves`.
- **`anime_kill.py`**: plays a random voice clip when *you* get a kill, a multi-kill, a heavy hit, an assist or die,
  by polling `/hudmsg`. It sends no input and changes no game files.
  - Copy `ayar.example.json` to `ayar.json` and put your in-game nick in `"nick"`.
  - Put your own `.wav` files in `sesler\kill`, `sesler\combo`, `sesler\hit`, `sesler\olum`, `sesler\motor`,
    `sesler\asist`. We used free anime voice clips whose licence does not allow redistribution, so none are included.
  - `python anime_kill.py --test` plays one of each; `--izle` logs matches without sound.
  - Optional ducking of the game's volume while a clip plays needs `pycaw`.

## Lessons from offline Test Flight experiments

We built a closed-loop flight controller on top of this telemetry (offline Test Flight only). The combat/targeting part
is not published (see the root README). What generalises:

- **Landing with a vector field** (the classic UAV path-following trick): the commanded course approaches the runway
  axis more steeply the further off-axis you are, capped (we used 60°). It converges from any direction. Pick the runway
  end that needs the least turning, aim at a point ~5 km out on the extended centreline, ~6° glide.
- **Never fly an orbit to fix a bad approach.** Our "360° correction" drifted kilometres; a racetrack (downwind leg two
  turn radii off the axis, one 180° turn onto an 8 km final) fixed endless circling.
- **Accumulate sub-pixel mouse moves.** Small corrections rounded to 0 every tick, and the aircraft landed on the taxiway.
- **Apply a vision correction only on a new frame.** Re-applying the same frame's error every control tick made the
  aircraft circle.
- **Close the loop on turn rate**, not on a predicted aim point: the predictor drifted and the aircraft circled at 2-3 °/s for 80 s.
- **Release all keys at start-up.** If the script dies while holding S, throttle stays at 0 next run.
- **Reset the camera (F3) before flying.** A TV-seeker view left open captured the mouse and crashed the aircraft.
- **Verify every weapon release by reading the HUD ammo counter as a number**, not by pixel diff (pixel diff said
  "not fired" for real launches). A launched missile dropped the counter after ~1.3 s.
- At 4K, template OCR thresholds tuned at 1080p silently deleted thin glyph strokes: scale every pixel constant with width.
