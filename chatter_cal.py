# -*- coding: utf-8 -*-
"""chatter-calibrator — measure a keyboard's switch chatter and derive debounce thresholds.

One file, standard library only. It does not filter anything by itself: it records raw key
events for about a minute, finds per-key chatter (a phantom press right after a release),
finds hold dropouts (a release in the middle of a hold), and writes a ready-made config for
one of the existing Windows chatter filters:

  * Keyboard Chatter Blocker (FreneticLLC) -> config.txt lines "key.S: 41", "measure_from: Release"
  * G915-Stutter-Fix      (lucduguaysita) -> config.json {"FilterMode": "BlockRelease", ...}

Usage:
    python chatter_cal.py --measure 65 --lang ru --report report.txt --emit kcb --emit-out config.txt
    python chatter_cal.py --measure 65 --emit g915 --emit-out config.json
    python chatter_cal.py --csv session.csv --report report.txt      # analyse an existing CSV
    python chatter_cal.py --simulate                                 # demo without a keyboard

CSV format for --csv: one event per line, "seconds,key,down|up".
"""
import argparse
import csv
import json
import os
import sys
import time

VERSION = "0.1.0"

# --- thresholds used for the analysis ------------------------------------------------------
CHATTER_GAP_MS = 100.0      # release -> press gap below this is suspicious
HOLD_MIN_MS = 150.0         # a hold longer than this, broken by a release, is a dropout
DUP_LIMIT_MS = 20.0         # press while already down within this gap = contact bounce
MIN_PRESSES = 20            # below this per key we refuse to recommend anything
WINDOW_MIN_MS, WINDOW_MAX_MS = 28, 45
HOLD_MIN_MS_OUT, HOLD_MAX_MS_OUT = 15, 25
MARGIN_MS = 4.0

# --- key names (compatible with both target tools) -----------------------------------------
NAMES = {0x20: "Space", 0x0D: "Return", 0x08: "Back", 0x09: "Tab", 0x1B: "Escape",
         0x10: "ShiftKey", 0x11: "ControlKey", 0x12: "Menu", 0x14: "Capital",
         0x21: "PageUp", 0x22: "PageDown", 0x23: "End", 0x24: "Home",
         0x25: "Left", 0x26: "Up", 0x27: "Right", 0x28: "Down",
         0x2D: "Insert", 0x2E: "Delete", 0x13: "Pause", 0x90: "NumLock"}
for _i in range(26):
    NAMES[0x41 + _i] = chr(0x41 + _i)
for _i in range(10):
    NAMES[0x30 + _i] = "D%d" % (((_i + 9) % 10) + 1)
NUMERIC = set()               # keys we cannot name for both tools -> report only


class Cancelled(Exception):
    """Raised inside record_phases when the caller asks to stop early."""


def key_name(vk):
    name = NAMES.get(vk)
    if name:
        return name
    NUMERIC.add(vk)
    return "VK_0x%02X" % vk


# --- recording -------------------------------------------------------------------------------
class Recorder(object):
    def __init__(self):
        self.events = []

    def add(self, t, name, is_down):
        self.events.append((float(t), str(name), bool(is_down)))

    def to_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["seconds", "key", "event"])
            for t, name, down in self.events:
                writer.writerow(["%.6f" % t, name, "down" if down else "up"])
        return path

    @classmethod
    def from_csv(cls, path):
        rec = cls()
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            for row in reader:
                if len(row) < 3:
                    continue
                try:
                    t = float(row[0])
                except ValueError:
                    continue
                rec.add(t, row[1].strip(), row[2].strip().lower() in ("down", "1", "true"))
        return rec


def record_phases(phases, quiet=False, on_phase=None, on_tick=None):
    """Install the hook and walk through phases [(prompt, seconds)]; return (Recorder, total).

    Used both by the console tool and by the GUI: on_phase(index, prompt, seconds) is called
    when a phase starts, on_tick(seconds_left) about five times a second.
    """
    import ctypes
    from ctypes import wintypes

    WH_KEYBOARD_LL = 13
    WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x100, 0x101, 0x104, 0x105
    LLKHF_INJECTED = 0x10

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("dwExtraInfo", ctypes.c_void_p)]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
    HOOKPROC = ctypes.CFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
    user32.SetWindowsHookExW.restype = ctypes.c_void_p
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, ctypes.c_void_p, wintypes.DWORD]
    user32.CallNextHookEx.restype = LRESULT
    user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
    kernel32.GetModuleHandleW.restype = ctypes.c_void_p

    rec = Recorder()

    def proc(n_code, w_param, l_param):
        try:
            if n_code >= 0 and w_param in (WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP):
                kb = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if not kb.flags & LLKHF_INJECTED:
                    rec.add(time.perf_counter(), key_name(kb.vkCode),
                            w_param in (WM_KEYDOWN, WM_SYSKEYDOWN))
        except Exception:
            pass
        return user32.CallNextHookEx(None, n_code, w_param, l_param)

    ref = HOOKPROC(proc)
    hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, ref, kernel32.GetModuleHandleW(None), 0)
    if not hook:
        raise RuntimeError("Не удалось поставить хук клавиатуры (ошибка %d)."
                           % ctypes.get_last_error())

    msg = wintypes.MSG()
    started = time.time()
    total = sum(secs for _, secs in phases)
    offset = 0.0
    try:
        for index, (prompt, seconds) in enumerate(phases):
            if on_phase:
                on_phase(index, prompt, seconds)
            if not quiet:
                print("[%4.0f с] %s" % (seconds, prompt))
            phase_end = offset + seconds
            last_tick = -1.0
            while time.time() - started < phase_end:
                while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
                left = phase_end - (time.time() - started)
                if on_tick and abs(left - last_tick) > 0.18:
                    last_tick = left
                    if on_tick(max(0.0, left)) is False:
                        raise Cancelled()
                time.sleep(0.004)
            offset = phase_end
    finally:
        user32.UnhookWindowsHookEx(ctypes.c_void_p(hook))
    return rec, total


PROMPTS = {
    "ru": ("Печатай этот текст, не торопись:  съешь же ещё этих мягких французских булок да выпей чаю",
           "Теперь блоки из одной буквы:  щщщ оооо аааа лллл дддд жжжж ээээ бббб",
           "Теперь удержания: зажми W и держи секунду, отпусти. Потом так же S, A, D. "
           "Повтори по три раза, не отпускай раньше времени."),
    "en": ("Type this text, please:  the quick brown fox jumps over the lazy dog",
           "Now type groups of one letter:  qqq oooo aaaa llll dddd jjjj eeee ssss",
           "Now HOLD keys: press and hold W for a second, release; then S, then A, then D. "
           "Repeat three times. Do not release early."),
}


def measure(seconds_pangram=25.0, seconds_repeats=20.0, seconds_holds=20.0, lang="ru",
            quiet=False):
    """Console helper: build the three prompts and record."""
    prompts = PROMPTS[lang]
    phases = [(prompts[0], seconds_pangram), (prompts[1], seconds_repeats),
              (prompts[2], seconds_holds)]
    return record_phases(phases, quiet=quiet)


# --- analysis --------------------------------------------------------------------------------
def classify(events, repeat_interval_ms=33.0):
    dup_limit = min(DUP_LIMIT_MS, repeat_interval_ms * 0.5)
    stats = {}
    for t, name, is_down in events:
        st = stats.setdefault(name, {"presses": 0, "dups": 0, "chatter_gaps": [], "honest_gaps": [],
                                     "breaks": 0, "short_breaks": 0, "holds": 0,
                                     "down": False, "last_down": None, "down_t": None,
                                     "last_up": None, "prev_hold_ms": 0.0})
        if is_down:
            if st["down"]:
                gap = None if st["last_down"] is None else (t - st["last_down"]) * 1000.0
                if gap is not None and gap < dup_limit:
                    st["dups"] += 1
                    st["chatter_gaps"].append(gap)
                st["last_down"] = t
                continue
            st["presses"] += 1
            st["down"] = True
            st["last_down"] = t
            st["down_t"] = t
            if st["last_up"] is not None:
                gap = (t - st["last_up"]) * 1000.0
                if gap < CHATTER_GAP_MS:
                    st["chatter_gaps"].append(gap)
                    if st["prev_hold_ms"] >= HOLD_MIN_MS:
                        st["breaks"] += 1
                    else:
                        st["short_breaks"] += 1
                else:
                    st["honest_gaps"].append(gap)
        else:
            if not st["down"]:
                continue
            hold = (t - st["down_t"]) * 1000.0 if st["down_t"] is not None else 0.0
            st["prev_hold_ms"] = hold
            if hold >= HOLD_MIN_MS:
                st["holds"] += 1
            st["down"] = False
            st["last_up"] = t
    return stats


def summarize(stats):
    out = {}
    for name, st in stats.items():
        gaps = st["chatter_gaps"]
        honest = st["honest_gaps"]
        out[name] = {"presses": st["presses"], "dups": st["dups"], "breaks": st["breaks"],
                     "short_breaks": st["short_breaks"], "holds": st["holds"],
                     "chatter_count": len(gaps),
                     "chatter_max_ms": round(max(gaps), 1) if gaps else None,
                     "chatter_med_ms": round(sorted(gaps)[len(gaps) // 2], 1) if gaps else None,
                     "honest_min_ms": round(min(honest), 1) if honest else None}
    return out


def verdict(item):
    if item["presses"] < MIN_PRESSES and item["chatter_count"] == 0:
        return "not enough data"
    if item["breaks"]:
        return "hold dropout"
    if item["chatter_count"] or item["dups"]:
        return "chatter after release"
    return "healthy"


def recommend(summary):
    recs = {}
    for name, item in summary.items():
        kind = verdict(item)
        if kind in ("healthy", "not enough data"):
            continue
        rec = {}
        if item["chatter_max_ms"] is not None:
            window = int(round(min(max(item["chatter_max_ms"] + MARGIN_MS, WINDOW_MIN_MS),
                                   WINDOW_MAX_MS)))
            rec["window_ms"] = window
            rec["release_hold_ms"] = int(round(min(max(window * 0.6, HOLD_MIN_MS_OUT),
                                                   HOLD_MAX_MS_OUT)))
        if item["breaks"]:
            rec["protect_hold"] = True
        if rec:
            recs[name] = rec
    return recs


# --- reports ---------------------------------------------------------------------------------
def render_report(summary, recs, seconds=None):
    lines = ["chatter-calibrator %s — keyboard measurement report" % VERSION]
    if seconds:
        lines.append("Recorded: %.0f s of typing and holds." % seconds)
    else:
        lines.append("Source: recorded events (duration not tracked).")
    lines.append("")
    head = "%-10s %7s %6s %8s %8s %11s %11s  %s" % (
        "key", "presses", "dups", "dropouts", "holds", "chatter max", "honest min", "verdict")
    lines.append(head)
    lines.append("-" * len(head))
    for name, item in sorted(summary.items(), key=lambda kv: (-kv[1]["breaks"], -kv[1]["chatter_count"],
                                                              -kv[1]["presses"])):
        lines.append("%-10s %7d %6d %8d %8d %11s %11s  %s" % (
            name, item["presses"], item["dups"], item["breaks"], item["holds"],
            ("%.1f ms" % item["chatter_max_ms"]) if item["chatter_max_ms"] is not None else "-",
            ("%.1f ms" % item["honest_min_ms"]) if item["honest_min_ms"] is not None else "-",
            verdict(item)))
    lines.append("")
    if recs:
        lines.append("Recommended settings:")
        for name, rec in sorted(recs.items()):
            parts = []
            if "window_ms" in rec:
                parts.append("debounce window %d ms" % rec["window_ms"])
            if "release_hold_ms" in rec:
                parts.append("release hold %d ms" % rec["release_hold_ms"])
            if rec.get("protect_hold"):
                parts.append("protect held keys")
            lines.append("  %-10s %s" % (name, ", ".join(parts)))
    else:
        lines.append("No chatter found: nothing to configure.")
    lines.append("")
    floor = _honest_floor(summary)
    if floor is None:
        lines.append("Safety: no honest repeat was captured, so the windows were not checked "
                     "against real retaps. Repeat the measurement and type some repeats.")
    else:
        worst = max([r.get("window_ms", 0) for r in recs.values()] or [0])
        if worst and worst >= floor:
            lines.append("WARNING: recommended window %d ms is NOT below the narrowest honest "
                         "repeat %.1f ms — the filter would swallow fast retaps. Lower "
                         "window_ms in the config." % (worst, floor))
        else:
            lines.append("Safety: the narrowest honest repeat measured was %.1f ms — the "
                         "largest recommended window (%d ms) stays below it." % (floor, worst))
    return "\n".join(lines)


def _honest_floor(summary):
    values = [i["honest_min_ms"] for i in summary.values() if i["honest_min_ms"] is not None]
    return min(values) if values else None


def write_json_report(path, summary, recs):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"tool": "chatter-calibrator", "version": VERSION,
                   "keys": summary, "recommendations": recs}, fh, ensure_ascii=False, indent=2)
    return path


# --- emitters ---------------------------------------------------------------------------------
def emit_kcb(recs, path, global_ms=None, measure_from="Release", auto_disable=None):
    """Keyboard Chatter Blocker config.txt: 'name: value' lines, per-key via 'key.<NAME>'."""
    lines = ["# Written by chatter-calibrator %s" % VERSION]
    if measure_from:
        lines.append("measure_from: %s" % measure_from)
    if global_ms is None:
        windows = [r["window_ms"] for r in recs.values() if "window_ms" in r]
        global_ms = max(windows) if windows else 45
    lines.append("global_chatter: %d" % int(global_ms))
    if auto_disable:
        lines.append("auto_disable_programs: %s" % "/".join(auto_disable))
    for name, rec in sorted(recs.items()):
        if name.startswith("VK_"):
            continue
        if "window_ms" in rec:
            lines.append("key.%s: %d" % (name, rec["window_ms"]))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def emit_g915(recs, path, base_config=None, min_repeat_ms=None):
    """G915-Stutter-Fix config.json: FilterMode + MinRepeatIntervalMs + PerKeyMinRepeatIntervalMs."""
    data = {}
    base_config = base_config or path          # по умолчанию сливаемся с тем файлом, куда пишем
    if base_config and os.path.exists(base_config):
        try:
            with open(base_config, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            data = {}
    data["FilterMode"] = "BlockRelease"            # protects held keys, what dropout keys need
    windows = [r["window_ms"] for r in recs.values() if "window_ms" in r]
    data["MinRepeatIntervalMs"] = float(min_repeat_ms or (max(windows) if windows else 45))
    per_key = dict(data.get("PerKeyMinRepeatIntervalMs") or {})
    for name, rec in sorted(recs.items()):
        if name.startswith("VK_"):
            continue
        if "window_ms" in rec:
            per_key[name] = float(rec["window_ms"])
    data["PerKeyMinRepeatIntervalMs"] = per_key
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return path


# --- demo / tests helper ------------------------------------------------------------------------
def simulate(seed=7):
    """Synthetic session: healthy D, chattering S (22–31 ms) and a dropout on Q."""
    import random
    rnd = random.Random(seed)
    rec = Recorder()
    t = 0.5
    for _ in range(28):                                  # clean key
        rec.add(t, "D", True)
        t += rnd.uniform(0.010, 0.020)
        rec.add(t, "D", False)
        t += rnd.uniform(0.180, 0.260)
    for _ in range(28):                                  # chatter on release
        rec.add(t, "S", True)
        t += rnd.uniform(0.010, 0.018)
        rec.add(t, "S", False)
        gap = rnd.uniform(0.022, 0.031)
        t += gap
        rec.add(t, "S", True)
        t += 0.012
        rec.add(t, "S", False)
        t += rnd.uniform(0.200, 0.300)
    for _ in range(8):                                   # hold dropouts
        rec.add(t, "Q", True)
        t += rnd.uniform(0.250, 0.400)
        rec.add(t, "Q", False)
        t += 0.020
        rec.add(t, "Q", True)
        t += rnd.uniform(0.300, 0.450)
        rec.add(t, "Q", False)
        t += rnd.uniform(0.250, 0.350)
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description="Measure keyboard chatter and emit filter configs.")
    ap.add_argument("--measure", type=float, default=0, metavar="SECONDS",
                    help="record a live session of this length (three phases)")
    ap.add_argument("--lang", default="ru", choices=["ru", "en"], help="prompt language")
    ap.add_argument("--csv", metavar="FILE", help="analyse an existing CSV instead of recording")
    ap.add_argument("--simulate", action="store_true", help="demo session, no keyboard needed")
    ap.add_argument("--report", metavar="FILE", help="write a text report")
    ap.add_argument("--json", metavar="FILE", help="write a JSON report")
    ap.add_argument("--emit", choices=["kcb", "g915"], help="config format to write")
    ap.add_argument("--emit-out", metavar="FILE", help="where to write the config")
    ap.add_argument("--global-ms", type=int, help="override the global threshold for KCB")
    ap.add_argument("--measure-from", default="Release", choices=["Release", "Press"],
                    help="KCB measurement mode (Release is what this tool measures)")
    ap.add_argument("--auto-disable", metavar="EXE", nargs="*",
                    help="KCB: programs to disable filtering in (e.g. game.exe)")
    ap.add_argument("--csv-out", metavar="FILE", help="save the raw recording as CSV")
    ap.add_argument("--version", action="version", version="chatter-calibrator %s" % VERSION)
    args = ap.parse_args(argv)

    seconds = None
    if args.csv:
        rec = Recorder.from_csv(args.csv)
    elif args.simulate:
        rec = simulate()
    elif args.measure > 0:
        rec, seconds = measure(args.measure * 0.4, args.measure * 0.3, args.measure * 0.3, args.lang)
    else:
        ap.print_help()
        return 2

    stats = classify(rec.events)
    summary = summarize(stats)
    recs = recommend(summary)

    print(render_report(summary, recs, seconds))
    if args.csv_out:
        print("\nraw recording: %s" % rec.to_csv(args.csv_out))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            fh.write(render_report(summary, recs, seconds) + "\n")
        print("report written: %s" % args.report)
    if args.json:
        print("json report: %s" % write_json_report(args.json, summary, recs))
    if args.emit:
        out = args.emit_out or ("config.txt" if args.emit == "kcb" else "config.json")
        if args.emit == "kcb":
            path = emit_kcb(recs, out, args.global_ms, args.measure_from, args.auto_disable)
        else:
            path = emit_g915(recs, out)
        print("config written: %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
