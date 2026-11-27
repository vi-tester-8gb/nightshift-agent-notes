# Premiere Pro CEP bridge for Claude Code

A dockable Premiere Pro panel with a chat box. Messages go to the **Claude Code CLI** running headless
(`claude -p --output-format stream-json`), and the agent drives Premiere back through a localhost bridge.
Tested on Premiere Pro 2027 (27.0) on Windows 11. The UI strings are Turkish.

```
Premiere panel (CEP, Node enabled)
  ├─ chat UI → spawns claude.exe -p ... (resumes the same session id)
  └─ HTTP bridge on 127.0.0.1:<random port>, random token → evalScript(...) → host.jsx (ExtendScript)
tools/pr.mjs  ← the agent calls this from its shell: baglam | yerlestir | oynatma | kare | jsx
```

## What the agent can do through `tools/pr.mjs`

| Command | Effect |
|---|---|
| `baglam` | Full sequence context as JSON: tracks, clips (start/end, source in-point, media path), playhead, in/out, selection |
| `yerlestir <file> <v\|a> <track> <seconds>` | Imports into a bin and overwrites onto that track at that time; adds tracks if missing |
| `oynatma <seconds>` | Moves the playhead |
| `kare <out.png> [seconds]` | Exports the frame under the playhead as PNG, so the agent can look at the result |
| `jsx "<code>"` / `jsxdosya <file>` | Runs raw ExtendScript |

With this the agent has: found kills in a game recording by scanning the kill feed, rendered alpha ProRes 4444 overlays
("+1 KILL"), placed sound effects on free audio tracks, cut an 11-minute match down to the kill scenes on a new
sequence, and added object-tracking boxes (YOLO + ByteTrack). Each step was checked with `kare` frames.

## Setup

1. Put the panel somewhere and edit the paths at the top of `panel/js/ana.js` (`KOK`) and in `tools/pr.mjs`.
2. Allow unsigned panels and link the folder: see `install.ps1` (sets `PlayerDebugMode` for CSXS 11-14 and makes a
   junction under `%APPDATA%\Adobe\CEP\extensions`).
3. Log the standalone Claude Code CLI in once from a normal terminal (`claude`, then `/login`).
4. Open a project, then *Window > Extensions > Gece Vardiyasi*.
5. Optional: copy `system-prompt.example.md` next to the panel as `sistem.md`; it is appended to the agent's system prompt.

## Gotchas we hit

- ExtendScript is ES3: there is **no `JSON` object**. `host.jsx` carries a tiny serializer (`GV.js`).
- `sequence.getInPointAsTime()` returns a large negative number when no in/out is set; treat `< 0` as unset.
- QE `exportFramePNG(timecode, path)` **appends `.png` itself**: pass the path without the extension.
- `overwriteClip(item, seconds)` worked with seconds; the code falls back to ticks if a build refuses.
- `createNewSequenceFromClips` gives the clip's frame size, so a 1280x800 recording gets a 1280x800 sequence.
- The CLI started from Premiere is a different process tree from any desktop app. If it says *Not logged in*, log the
  CLI in once from a normal terminal; the panel shows a button that opens one.
- `--include-partial-messages` makes text stream token by token; tool calls arrive as whole `assistant` messages.
- Headless runs can be long (setting up YOLO and a 2,566-frame CPU detection pass took ~18 min end to end). The panel has a Stop button that kills
  the process tree (`taskkill /T /F`).
