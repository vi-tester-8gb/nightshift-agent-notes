# Resident Evil Village: game-state telemetry for agents (single-player)

An agent that plays or assists in a single-player game needs state, not just screenshots. With
[REFramework](https://github.com/praydog/REFramework) installed, a Lua script can export that state to a JSON file
the agent polls.

## Files

- **`claude_telemetri.lua`**: put it in `reframework/autorun/`. About 10 times per second it writes
  `reframework/data/claude_telemetri.json`: player HP and position, nearby enemies with HP and position, the active weapon
  and similar. By default it only **reads**.
  It also has opt-in single-player cheats we used for achievement runs (`god`, `onehit` with a boss HP threshold,
  `boss`, `ammo`). They stay off unless you turn them on.
- **`kontrol.py`**: Python helper that sends keyboard/mouse input with `SendInput` scan codes (games often ignore virtual-key
  events) and summarises the telemetry. Set `REV_TELEMETRY` to the JSON path if your Steam library is elsewhere.
  - `kontrol.py tel`: telemetry summary
  - `kontrol.py key NAME [ms]`, `hold "W SHIFT" ms`, `look DX DY`, `click [left|right]`
  - `kontrol.py turnto X Z`: closed-loop camera turn towards a world point using the telemetry heading

## Notes

- RE Engine objects are reached through `sdk.get_managed_singleton(...)` / `sdk.find_type_definition(...)` and
  `:call()` / `:get_field()`. The script wraps every access in `pcall`, because objects come and go between game areas.
- It writes the file every 6th frame (`EVERY_N_FRAMES`), about 10 Hz, which was plenty for an agent polling it.
- Mouse look needs raw relative input (`MOUSEEVENTF_MOVE`) plus `SetProcessDPIAware()`, otherwise distances scale with
  Windows display scaling.
- Steam's local achievement schema lives in `appcache/stats/UserGameStatsSchema_<appid>.bin` (binary KeyValues), which is
  handy for building an achievement checklist offline.
