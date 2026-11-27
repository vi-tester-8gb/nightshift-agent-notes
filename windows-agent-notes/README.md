# Windows notes for agents (Claude desktop app, games, audio)

Things that cost us real time on one Windows 11 laptop. Short, with the fix that worked.

## Claude desktop app: your shell is inside an MSIX package

The Code tab's shell runs inside the Claude MSIX package. Consequences we confirmed:

- **HKCU writes go to a private hive.** Your writes "succeed" and read back fine in your own shell, but the real user
  never sees them (cursor schemes, mouse settings, app settings, `PlayerDebugMode`...). Your HKCU reads are an old
  snapshot plus your own writes.
- **New files under `%APPDATA%` / `%LOCALAPPDATA%` can land in the package's `LocalCache`** (`pip install --user` did).
  Other paths (`C:\Tools`, Temp, OneDrive) and HKLM are real.
- **Programs you start inherit this.** Their settings vanish too.
- **Fix:** run user-level changes as a one-off scheduled task, then verify through a task as well:
  ```powershell
  $a = New-ScheduledTaskAction -Execute powershell.exe -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\Tools\job.ps1'
  $p = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive
  Register-ScheduledTask -TaskName OneOffJob -Action $a -Principal $p -Force | Out-Null
  Start-ScheduledTask OneOffJob   # wait until State is no longer 'Running', read the job's log, then:
  Unregister-ScheduledTask OneOffJob -Confirm:$false
  ```
  `explorer.exe <file>` also launches things outside the package.
- `SystemParametersInfo` "set" calls fail from inside the package.

## Elevation and input

- Batch all elevated steps into **one** script and run it with `Start-Process powershell -Verb RunAs`: one UAC prompt,
  results in a log file. A UAC prompt left alone times out after about 2 minutes.
- Elevated windows (installers, some device tools) ignore input from a normal process (**UIPI**). Drive them from inside
  the elevated script instead (UI Automation, or `SetProcessDPIAware()` + `mouse_event`), and screenshot before
  pressing OK.
- Games often ignore virtual-key events: send **scan codes** with `SendInput`.

## Small things

- `localhost` may try IPv6 first: ~2 s per request against IPv4-only local servers. Use `127.0.0.1`.
- Equalizer APO reads its `config.txt` **without a BOM**. Windows PowerShell 5.1 `Set-Content -Encoding UTF8` writes one;
  use `[IO.File]::WriteAllText(path, text, (New-Object Text.UTF8Encoding($false)))`.
- Python `-I` (isolated mode) ignores `PYTHONIOENCODING`; call `sys.stdout.reconfigure(encoding='utf-8')` when printing
  non-ASCII to a non-UTF-8 console.
- [Everything](https://www.voidtools.com/)'s `es.exe` finds any file on the disk in milliseconds; much faster than
  recursive `Get-ChildItem`.
- Defender's command-line scan of a big zip full of jars (e.g. Ghidra) can run for 15+ minutes. Scanning the extracted
  folder finished much sooner.

## Rainbow Six Siege (PC)

- **"Couldn't start the game / check your connection" loop, `launcher_log` shows `Demux connection is not set up due to 1006`.**
  In our case TLS to `dmx.upc.ubisoft.com` (203.132.0.0/16) failed from the ISP's route while everything else worked.
  Test first: `curl -v https://dmx.upc.ubisoft.com`. Clearing the Ubisoft launcher cache did not help. Cloudflare WARP
  fixed it, and a **split tunnel that sends only 203.132.0.0/16 through WARP** kept match ping normal (full WARP added
  ~60 ms because match servers were on AWS). We did it by excluding everything else: the 18 CIDR ranges that make up the
  complement of 203.132.0.0/16, each added with `warp-cli tunnel ip add-range`. Undo with `warp-cli tunnel ip reset`.
- **Voice chat input device in `GameSettings.ini`** (`AudioInputVoiceChatDevice`) is a 32-bit **FNV-1** hash
  (multiply, then XOR) of the endpoint id string `{0.0.1.00000000}.{guid}`, written as a signed int32. Edit only while the
  game is closed.
- Bluetooth headsets: if any app opens the headset's own mic, Windows switches it to the Hands-Free profile and game
  audio drops to mono 16 kHz. Use a separate mic for voice chat.
