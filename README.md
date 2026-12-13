# chatter-calibrator

**Measure your keyboard's real switch chatter and get ready-made thresholds for the debounce
filter you already use.** One file, standard library only, no network, nothing to install.

Chatter filters ship with guesses: Keyboard Chatter Blocker defaults to a global 100 ms window,
G915-Stutter-Fix to 28 ms. Real keyboards differ — the unit this tool was written on chattered at
**13–31 ms**, so a 28 ms window still let presses through, while a 100 ms window would have eaten
honest fast typing. This tool measures *your* keyboard and writes the numbers into the config of
the filter you use.

```
$ python chatter_cal.py --measure 65 --report report.txt --emit kcb --emit-out config.txt

chatter-calibrator 0.1.0 — keyboard measurement report
Recorded: 65 s of typing and holds.

key        presses   dups dropouts    holds chatter max  honest min  verdict
----------------------------------------------------------------------------
Q               16      0        8       16     20.0 ms    252.7 ms  hold dropout
S               56      0        0        0     29.9 ms    200.0 ms  chatter after release
D               28      0        0        0           -    183.7 ms  healthy

Recommended settings:
  Q          debounce window 35 ms, release hold 21 ms, protect held keys
  S          debounce window 40 ms, release hold 24 ms

Safety: the narrowest honest repeat measured was 183.7 ms — the recommended windows stay well below it.
```

## Why this exists

Two different defects look alike and are fixed differently:

| Defect | What the user feels | What to do |
|---|---|---|
| **Chatter after release** | "thiss becomess thiis" — one tap, two characters | drop the phantom press that arrives right after a release |
| **Hold dropout** | a held `W`/`S` stops; a shortcut with held `Ctrl` breaks | protect held keys: hold the release for a few ms and cancel it if a press follows |

Most tools only fix the first one. A filter that only drops duplicate presses still lets the
phantom *release* through, so the character stops moving mid-hold — see
[Keyboard Chatter Blocker issue #12](https://github.com/FreneticLLC/KeyboardChatterBlocker/issues/12),
open since 2021.

This tool measures both and tells you which one your keyboard has, per key.

## Install

* Windows 10/11, Python 3.9+ (tested on 3.12).
* No dependencies, no admin rights, no network calls.

```bat
git clone https://github.com/UniSoil/chatter-calibrator
cd chatter-calibrator
python chatter_cal.py --measure 65
```

## The minute it asks for

Three short phases, because one is not enough:

1. **Text** (~25 s) — dense typing, catches releases that chatter.
2. **One-letter blocks** (`щщщ оооо аааа…` / `qqq oooo aaaa…`) (~20 s) — the harshest test for the
   keys people complain about.
3. **Holds** (~20 s) — press and hold `W`, `S`, `A`, `D` for a second each, release, repeat.
   Without this phase dropouts are invisible: a dropout only happens *during* a hold.

Prompts are available in Russian and English (`--lang ru|en`).

## Applying the result

### Keyboard Chatter Blocker

`config.txt` next to the executable (or in its config folder). The file is `name: value` lines,
per-key settings are `key.<NAME>`, and the measurement mode matters:

```text
measure_from: Release
global_chatter: 40
key.S: 40
key.Q: 35
```

```bat
python chatter_cal.py --measure 65 --emit kcb --emit-out "C:\path\to\KeyboardChatterBlocker\config.txt"
```

`measure_from: Release` is required: this tool measures the gap **after a release**, which is what
that mode uses. `--auto-disable game.exe` adds a program to `auto_disable_programs`.

### G915-Stutter-Fix

`config.json` next to the executable; the tool merges into the existing file instead of
overwriting your other settings:

```bat
python chatter_cal.py --measure 65 --emit g915 --emit-out "C:\path\to\G915-Stutter-Fix\config.json"
```

```json
{
  "FilterMode": "BlockRelease",
  "MinRepeatIntervalMs": 40.0,
  "PerKeyMinRepeatIntervalMs": { "S": 40.0, "Q": 35.0 }
}
```

`BlockRelease` is chosen because every key that showed a dropout needs protected releases.
Switch to `BlockRepress` per profile if you only care about typing, not games.

## How the numbers are chosen

1. A phantom press counts as chatter when it arrives **within 100 ms** of a release; presses during
   a hold are ignored, so OS auto-repeat (every ~33 ms) never looks like a defect.
2. Contacts that double down without any release (gap under 20 ms) count as chatter too.
3. The recommended window is **the largest chatter gap + 10 ms**, clamped to **35–80 ms**.
4. The release hold is **0.6 × the window**, clamped to **20–60 ms**.
5. A key with fewer than **20 presses** is not touched — there is no data to justify a number.
6. The report always prints the **narrowest honest repeat** it measured. If that number ever comes
   close to a recommended window, do not apply the window: the keyboard needs a new switch, not
   tighter filtering.

## Limitations, honestly

* It **does not filter anything**. It is a measuring device plus a config generator; pair it with a
  filter.
* The hook is a normal user-mode `WH_KEYBOARD_LL` hook: input aimed at **administrator windows** is
  invisible to it. If you measure with an elevated app focused, you will record nothing.
* Injected keystrokes (RDP, macros, text expanders) are ignored, so a remote-desktop session is not
  a valid measurement.
* Games using Raw Input or a kernel anti-cheat can be blind to any user-mode filter — no tool in
  this space can fix that, and this one does not pretend to.
* One keyboard at a time; no per-application profiles.
* Thresholds are derived from a one-minute sample. Remeasure after a month if the switch keeps
  wearing down.

## Tests

```bat
python -m unittest discover -s tests -v
```

14 checks, no keyboard and no Windows APIs involved: classification of the three defect types,
auto-repeat must not be mistaken for chatter, threshold clamping, both config emitters (including
merging into an existing G915-Stutter-Fix config), CSV round-trip.

A demo run needs no hardware:

```bat
python chatter_cal.py --simulate --report examples/report-example.txt --emit kcb --emit-out examples/kcb-config-example.txt
```

## Privacy

Everything happens locally. The tool never opens a socket, never uploads the recording, and writes
only the files you name on the command line.

## Credits and prior art

* [Keyboard Chatter Blocker](https://github.com/FreneticLLC/KeyboardChatterBlocker) (MIT) — the
  mature, most used Windows chatter filter; its per-key threshold idea inspired this tool's output
  format.
* [G915-Stutter-Fix](https://github.com/lucduguaysita/G915-Stutter-Fix) (MIT) — the same two-mode
  approach (`BlockRepress` / `BlockRelease`), and a very useful reminder that "held keys let go" is
  a separate defect from "keys double".
* Measured reference unit: a Logitech G915 X whose `S` and `Q` chattered at 13–31 ms and dropped
  holds 20 ms after a release.

## License

MIT — see [LICENSE](LICENSE).
