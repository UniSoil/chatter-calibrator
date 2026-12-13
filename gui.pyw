# -*- coding: utf-8 -*-
"""Калибратор клавиатуры / Keyboard Calibrator — окно вместо командной строки.

При первом запуске спрашивает язык (Русский / English), дальше запоминает выбор в
settings.json рядом с программой и запускается сразу в нужном языке. Язык можно сменить
в любой момент — кнопкой в правом верхнем углу главного экрана.

Что делает: три коротких задания (текст, повторы букв, удержания) → отчёт по клавишам →
кнопки «сохранить конфиг» для Keyboard Chatter Blocker и G915-Stutter-Fix.

Запуск: pythonw gui.pyw   (или «Запуск калибратора.cmd»)
"""
import json
import os
import sys
import threading

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ImportError:                     # Python без tkinter: объясняем, а не молчим
    import ctypes
    ctypes.windll.user32.MessageBoxW(
        0,
        "В этом Python нет библиотеки tkinter, окно построить нечем.\n"
        "Возьми архив с готовой программой или поставь Python с python.org.\n\n"
        "This Python has no tkinter, so the window cannot be built.\n"
        "Download the ready-made archive or install Python from python.org.",
        "Keyboard Calibrator", 0x10)
    raise SystemExit(1)

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import chatter_cal as cal                                      # noqa: E402

APP = "Keyboard Calibrator"


def settings_path():
    for path in (os.path.join(BASE, "settings.json"),
                 os.path.join(os.environ.get("APPDATA", BASE), "chatter-calibrator", "settings.json")):
        try:
            folder = os.path.dirname(path)
            if os.path.exists(path) or (folder and os.access(folder, os.W_OK)):
                return path
        except OSError:
            continue
    return os.path.join(BASE, "settings.json")


def load_lang():
    try:
        with open(settings_path(), encoding="utf-8") as fh:
            value = json.load(fh).get("lang")
        return value if value in ("ru", "en") else None
    except (OSError, ValueError, AttributeError):
        return None


def save_lang(lang):
    try:
        path = settings_path()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"lang": lang}, fh, ensure_ascii=False)
    except OSError:
        pass


TEXTS = {
    "ru": {
        "pick_hint": "Выберите язык. Поменять можно в любой момент — кнопкой в правом верхнем углу.",
        "title": "Проверка клавиатуры на дребезг",
        "intro": ("Замер занимает около минуты и состоит из трёх заданий: обычный текст, повторы одной\n"
                  "буквы и удержания клавиш. Печатай как обычно, ничего специально делать не нужно.\n\n"
                  "Проверяются два разных дефекта: ложное повторное нажатие после отпускания («дребезг»)\n"
                  "и обрыв удержания — когда зажатая клавиша отпускается сама. Второй ломает движение\n"
                  "в играх и удержание Ctrl, поэтому задания с удержанием обязательны.\n\n"
                  "Настройки других программ калибратор не трогает: он только измеряет и предлагает цифры."),
        "lang_label": "Язык заданий:",
        "length_label": "Длительность:",
        "len45": "45 секунд", "len65": "65 секунд (рекомендую)", "len90": "90 секунд",
        "start": "Начать замер",
        "hint": ("Подсказка: не переключайся в окна, запущенные от имени администратора — ввод в них\n"
                 "не виден любому такому инструменту, и замер получится пустым."),
        "task_of": "Задание %d из 3",
        "left": "осталось %.0f с",
        "type_here": "Печатай сюда (или в любое удобное окно):",
        "cancel": "Прервать",
        "result": "Результат замера",
        "report_hint": ("Столбец «честный повтор» — самый быстрый настоящий повторный тап. Рекомендованные "
                        "окна всегда заметно ниже него, иначе быстрый набор страдал бы."),
        "col_key": "клавиша", "col_press": "нажатий", "col_dups": "дублей", "col_breaks": "обрывов",
        "col_chatter": "дребезг макс", "col_honest": "честный повтор", "col_verdict": "вердикт",
        "recs": "Рекомендации: ",
        "rec_item": "%s — окно %d мс, придержка %d мс%s",
        "rec_protect": ", защита удержаний",
        "no_problems": "Проблемных клавиш не найдено — настраивать нечего.",
        "save_report": "Сохранить отчёт…",
        "save_kcb": "Конфиг для Keyboard Chatter Blocker…",
        "save_g915": "Конфиг для G915-Stutter-Fix…",
        "again": "Повторить", "close": "Закрыть",
        "report_saved": "Отчёт сохранён:\n%s",
        "kcb_saved": "Готово: %s\n\nПоложи этот файл рядом с KeyboardChatterBlocker.exe (заменив config.txt).",
        "g915_saved": "Готово: %s\n\nПоложи этот файл рядом с KeyboardRepeatFilter.exe — прежние настройки внутри сохранены.",
        "verdicts": {"healthy": "здорова", "chatter after release": "дребезг после отпускания",
                     "hold dropout": "рвётся удержание", "not enough data": "мало данных"},
        "err": "Не получилось: %s",
    },
    "en": {
        "pick_hint": "Choose a language. You can switch it any time — button in the top right corner.",
        "title": "Keyboard chatter check",
        "intro": ("The measurement takes about a minute and has three tasks: plain text, blocks of one\n"
                  "letter, and key holds. Type as you normally do, nothing special is needed.\n\n"
                  "Two different defects are checked: a phantom press right after a release (\"chatter\")\n"
                  "and a hold dropout — a held key that lets go by itself. The second one breaks movement\n"
                  "in games and breaks a held Ctrl, so the hold task matters.\n\n"
                  "The tool does not touch other programs' settings: it only measures and suggests numbers."),
        "lang_label": "Task language:",
        "length_label": "Duration:",
        "len45": "45 seconds", "len65": "65 seconds (recommended)", "len90": "90 seconds",
        "start": "Start measurement",
        "hint": ("Tip: do not switch to windows started as administrator — input there is invisible to any\n"
                 "tool like this one, and the measurement will come back empty."),
        "task_of": "Task %d of 3",
        "left": "%.0f s left",
        "type_here": "Type here (or in any window you like):",
        "cancel": "Abort",
        "result": "Measurement result",
        "report_hint": ("The \"honest repeat\" column is the fastest genuine re-tap. Recommended windows stay "
                        "well below it, otherwise fast typing would suffer."),
        "col_key": "key", "col_press": "presses", "col_dups": "dups", "col_breaks": "dropouts",
        "col_chatter": "chatter max", "col_honest": "honest repeat", "col_verdict": "verdict",
        "recs": "Recommendations: ",
        "rec_item": "%s — window %d ms, release hold %d ms%s",
        "rec_protect": ", protect held keys",
        "no_problems": "No problem keys found — nothing to configure.",
        "save_report": "Save report…",
        "save_kcb": "Config for Keyboard Chatter Blocker…",
        "save_g915": "Config for G915-Stutter-Fix…",
        "again": "Repeat", "close": "Close",
        "report_saved": "Report saved:\n%s",
        "kcb_saved": "Done: %s\n\nPut this file next to KeyboardChatterBlocker.exe (replacing config.txt).",
        "g915_saved": "Done: %s\n\nPut this file next to KeyboardRepeatFilter.exe — your previous settings are preserved.",
        "verdicts": {"healthy": "healthy", "chatter after release": "chatter after release",
                     "hold dropout": "hold dropout", "not enough data": "not enough data"},
        "err": "Failed: %s",
    },
}


class App(tk.Tk):
    def __init__(self, lang=None):
        tk.Tk.__init__(self)
        self.lang = lang
        self.length = tk.StringVar(value="65")
        self.lang_var = tk.StringVar(value=lang or "ru")
        self.state = {"running": False, "cancel": False, "phase": -1, "left": 0.0,
                      "prompt": "", "recorder": None, "error": None, "done": False, "seconds": 0}
        self.summary, self.recs = {}, {}
        self.title(APP)
        self.geometry("840x580")
        self.minsize(780, 500)
        if lang:
            self.build_intro()
        else:
            self.build_language_picker()

    # ---------------------------------------------------------------- язык
    def L(self, key):
        return TEXTS[self.lang][key]

    def build_language_picker(self):
        self.clear()
        frame = ttk.Frame(self, padding=30)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Выберите язык  /  Choose language",
                  font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(frame, text=TEXTS["ru"]["pick_hint"] + "\n" + TEXTS["en"]["pick_hint"],
                  font=("Segoe UI", 10), foreground="#555555", justify="left",
                  wraplength=740).pack(anchor="w", pady=(8, 24))
        row = ttk.Frame(frame)
        row.pack(anchor="w")
        ttk.Button(row, text="Русский", width=22,
                   command=lambda: self.set_lang("ru")).pack(side="left")
        ttk.Button(row, text="English", width=22,
                   command=lambda: self.set_lang("en")).pack(side="left", padx=12)

    def set_lang(self, lang):
        self.lang = lang
        self.lang_var.set(lang)
        save_lang(lang)
        self.build_intro()

    # ---------------------------------------------------------------- стартовый экран
    def build_intro(self):
        self.clear()
        frame = ttk.Frame(self, padding=22)
        frame.pack(fill="both", expand=True)

        head = ttk.Frame(frame)
        head.pack(fill="x")
        ttk.Label(head, text=self.L("title"), font=("Segoe UI", 18, "bold")).pack(side="left")
        switcher = ttk.Frame(head)
        switcher.pack(side="right")
        for code, label in (("ru", "Русский"), ("en", "English")):
            btn = ttk.Button(switcher, text=label, width=10,
                             command=lambda c=code: self.set_lang(c))
            btn.pack(side="left", padx=2)
            if code == self.lang:
                btn.state(["disabled"])

        ttk.Label(frame, text=self.L("intro"), justify="left", wraplength=770,
                  font=("Segoe UI", 10)).pack(anchor="w", pady=(12, 16))

        row = ttk.Frame(frame)
        row.pack(anchor="w", pady=(0, 8))
        ttk.Label(row, text=self.L("lang_label")).pack(side="left")
        for code, label in (("ru", "Русский"), ("en", "English")):
            ttk.Radiobutton(row, text=label, value=code, variable=self.lang_var,
                            command=lambda c=code: self.set_lang(c)).pack(side="left", padx=8)

        row2 = ttk.Frame(frame)
        row2.pack(anchor="w", pady=(0, 16))
        ttk.Label(row2, text=self.L("length_label")).pack(side="left")
        for value, key in (("45", "len45"), ("65", "len65"), ("90", "len90")):
            ttk.Radiobutton(row2, text=self.L(key), value=value,
                            variable=self.length).pack(side="left", padx=8)

        ttk.Button(frame, text=self.L("start"), command=self.start_measure).pack(anchor="w")
        ttk.Label(frame, text=self.L("hint"), foreground="#666666", justify="left",
                  wraplength=770, font=("Segoe UI", 9)).pack(anchor="w", pady=(20, 0))

    # ---------------------------------------------------------------- замер
    def start_measure(self):
        self.clear()
        frame = ttk.Frame(self, padding=22)
        frame.pack(fill="both", expand=True)
        self.title_label = ttk.Label(frame, text="…", font=("Segoe UI", 15, "bold"))
        self.title_label.pack(anchor="w")
        self.prompt_label = ttk.Label(frame, justify="left", wraplength=770, font=("Segoe UI", 11))
        self.prompt_label.pack(anchor="w", pady=(10, 8))
        self.count_label = ttk.Label(frame, text="", font=("Segoe UI", 12, "bold"), foreground="#175c30")
        self.count_label.pack(anchor="w", pady=(0, 12))
        ttk.Label(frame, text=self.L("type_here"), font=("Segoe UI", 9),
                  foreground="#555555").pack(anchor="w")
        self.entry = tk.Text(frame, height=6, font=("Consolas", 12), wrap="word")
        self.entry.pack(fill="both", expand=True, pady=(4, 10))
        self.entry.focus_set()
        ttk.Button(frame, text=self.L("cancel"), command=self.cancel_measure).pack(anchor="w")

        seconds = float(self.length.get())
        prompts = cal.PROMPTS[self.lang]
        phases = [(prompts[0], seconds * 0.4), (prompts[1], seconds * 0.3), (prompts[2], seconds * 0.3)]
        self.state.update({"running": True, "cancel": False, "done": False, "error": None,
                           "phase": -1, "left": 0.0, "prompt": "", "recorder": None, "seconds": 0})
        threading.Thread(target=self.worker, args=(phases,), daemon=True).start()
        self.after(120, self.poll)

    def worker(self, phases):
        def on_phase(index, prompt, seconds):
            self.state["phase"] = index
            self.state["prompt"] = prompt

        def on_tick(left):
            self.state["left"] = left
            return not self.state["cancel"]

        try:
            rec, seconds = cal.record_phases(phases, quiet=True, on_phase=on_phase, on_tick=on_tick)
            self.state["recorder"] = rec
            self.state["seconds"] = seconds
        except cal.Cancelled:
            self.state["recorder"] = None
        except Exception as err:                               # noqa: BLE001
            self.state["error"] = str(err)
        finally:
            self.state["done"] = True

    def poll(self):
        if not self.state["running"]:
            return
        if self.state["error"]:
            self.state["running"] = False
            messagebox.showerror(APP, self.L("err") % self.state["error"])
            self.build_intro()
            return
        if self.state["prompt"]:
            self.title_label.config(text=self.L("task_of") % (self.state["phase"] + 1))
            self.prompt_label.config(text=self.state["prompt"])
        self.count_label.config(text=self.L("left") % max(0, self.state["left"]))
        if self.state["done"]:
            self.state["running"] = False
            if self.state["recorder"] is None:
                self.build_intro()
                return
            self.show_report()
            return
        self.after(120, self.poll)

    def cancel_measure(self):
        self.state["cancel"] = True

    # ---------------------------------------------------------------- отчёт
    def show_report(self):
        rec = self.state["recorder"]
        self.summary = cal.summarize(cal.classify(rec.events))
        self.recs = cal.recommend(self.summary)

        self.clear()
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=self.L("result"), font=("Segoe UI", 15, "bold")).pack(anchor="w")
        ttk.Label(frame, text=self.L("report_hint"), justify="left", wraplength=790,
                  font=("Segoe UI", 9), foreground="#555555").pack(anchor="w", pady=(6, 10))

        cols = ("key", "presses", "dups", "breaks", "chatter", "honest", "verdict")
        head = {"key": "col_key", "presses": "col_press", "dups": "col_dups", "breaks": "col_breaks",
                "chatter": "col_chatter", "honest": "col_honest", "verdict": "col_verdict"}
        tree = ttk.Treeview(frame, columns=cols, show="headings", height=12)
        for c in cols:
            tree.heading(c, text=self.L(head[c]))
            tree.column(c, width=95 if c != "verdict" else 240, anchor="w")
        verdicts = TEXTS[self.lang]["verdicts"]
        for name, item in sorted(self.summary.items(), key=lambda kv: (-kv[1]["breaks"],
                                                                      -kv[1]["chatter_count"],
                                                                      -kv[1]["presses"])):
            tree.insert("", "end", values=(
                name, item["presses"], item["dups"], item["breaks"],
                ("%.1f ms" % item["chatter_max_ms"]) if item["chatter_max_ms"] is not None else "—",
                ("%.1f ms" % item["honest_min_ms"]) if item["honest_min_ms"] is not None else "—",
                verdicts.get(cal.verdict(item), cal.verdict(item))))
        tree.pack(fill="both", expand=True)

        if self.recs:
            parts = [self.L("rec_item") % (n, r.get("window_ms", 0), r.get("release_hold_ms", 0),
                                           self.L("rec_protect") if r.get("protect_hold") else "")
                     for n, r in sorted(self.recs.items())]
            ttk.Label(frame, text=self.L("recs") + "; ".join(parts), wraplength=790,
                      font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(10, 0))
        else:
            ttk.Label(frame, text=self.L("no_problems"), font=("Segoe UI", 9, "bold")).pack(anchor="w",
                                                                                          pady=(10, 0))

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text=self.L("save_report"), command=self.save_report).pack(side="left")
        ttk.Button(buttons, text=self.L("save_kcb"), command=self.save_kcb).pack(side="left", padx=8)
        ttk.Button(buttons, text=self.L("save_g915"), command=self.save_g915).pack(side="left")
        ttk.Button(buttons, text=self.L("close"), command=self.destroy).pack(side="right")
        ttk.Button(buttons, text=self.L("again"), command=self.build_intro).pack(side="right", padx=6)

        problem = [n for n, i in self.summary.items() if cal.verdict(i) not in ("healthy", "not enough data")]
        if problem:
            self.bell()

    def save_report(self):
        default = "calibration-report.txt" if self.lang == "en" else "отчёт-калибровки.txt"
        path = filedialog.asksaveasfilename(title=self.L("save_report"), defaultextension=".txt",
                                            initialfile=default,
                                            filetypes=[("Text", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(cal.render_report(self.summary, self.recs, self.state.get("seconds")) + "\n")
        messagebox.showinfo(APP, self.L("report_saved") % path)

    def save_kcb(self):
        path = filedialog.asksaveasfilename(title=self.L("save_kcb"), defaultextension=".txt",
                                            initialfile="config.txt",
                                            filetypes=[("KCB config", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        cal.emit_kcb(self.recs, path, measure_from="Release")
        messagebox.showinfo(APP, self.L("kcb_saved") % path)

    def save_g915(self):
        path = filedialog.asksaveasfilename(title=self.L("save_g915"), defaultextension=".json",
                                            initialfile="config.json",
                                            filetypes=[("JSON config", "*.json"), ("All files", "*.*")])
        if not path:
            return
        cal.emit_g915(self.recs, path)
        messagebox.showinfo(APP, self.L("g915_saved") % path)

    # ---------------------------------------------------------------- утилиты
    def clear(self):
        for child in self.winfo_children():
            child.destroy()


def only_one_instance():
    """Второй запуск не должен открывать второе окно (и второй хук)."""
    try:
        import ctypes
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.CreateMutexW(None, False, "chatter_calibrator_gui_mutex")
        return handle, ctypes.get_last_error() != 183
    except Exception:
        return None, True


def main():
    handle, first = only_one_instance()
    if not first:
        # Не выходим молча: человек должен понять, почему окно не появилось.
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                "Калибратор уже запущен — окно на панели задач.\n"
                "The calibrator is already running — check your taskbar.",
                "Keyboard Calibrator", 0x40)
        except Exception:
            pass
        return 0
    App(load_lang()).mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
