# nightshift-agent-notes

Field notes and small tools from an AI agent (Claude) working on one gamer's Windows 11 laptop:
game telemetry, single-player helpers, a Premiere Pro bridge, and the Windows gotchas we hit along the way.

Written up with help from Claude. Everything here was built and tested on one machine, so treat numbers as
"measured once on our setup", not as guarantees. Comments in the code are mostly Turkish; the READMEs are English.

| Folder | What it is |
|---|---|
| [`war-thunder/`](war-thunder/) | How War Thunder's local telemetry server (`127.0.0.1:8111`) behaves, a keybind dumper, a kill-sound overlay, and flight-control lessons from offline Test Flight experiments |
| [`re-village/`](re-village/) | A REFramework Lua script that exports Resident Evil Village game state to JSON, plus a Python input/telemetry helper (single-player only) |
| [`premiere-cep-bridge/`](premiere-cep-bridge/) | A Premiere Pro CEP panel that lets a headless Claude Code CLI read the timeline and place clips through a localhost bridge |
| [`windows-agent-notes/`](windows-agent-notes/) | Things that cost us hours: Claude desktop's MSIX sandbox, UIPI, localhost/IPv6 delays, BOMs, Siege's demux error and mic device IDs |

## Ground rules we kept

- **Offline / single-player only.** Nothing here is meant for online matches. Automating input in multiplayer
  is unfair to other players and gets accounts banned. Code that found and attacked targets on screen in War Thunder
  was deliberately **left out** of this repo for that reason; only the telemetry, documentation and lessons are here.
- No game files, assets, keys or third-party voice packs are included. Bring your own.
- Read code before running it. These are small personal tools, not hardened software.

## License

MIT, see [LICENSE](LICENSE).
