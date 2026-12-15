# Калибратор клавиатуры · Keyboard Calibrator

Замеряет реальный дребезг клавиш и выдаёт готовые цифры для фильтра, который у тебя уже стоит.
Ничего не фильтрует сам — только измеряет.

[Русский](#русский) · [English](#english) · [Благодарности / Thanks](#благодарности-существующим-фильтрам--thanks-to-the-existing-filters)

---

## Русский

### С чего всё началось: Logitech G915 X

Клавиатура была новой, из коробки, и вела себя так: `S` и `Q` давали **ложное повторное нажатие
через 13–31 мс после отпускания**, а на `S` вдобавок **рвалось удержание** — зажатая клавиша
отпускалась сама, и через 20 мс приходило новое нажатие. При наборе это выглядело как `thiss`
вместо `this`, в игре — как «не бежит» и «не стрейфит», в шорткатах — как `Ctrl`, который сам
отпустился.

Готовые фильтры не подошли: у одного общий порог 100 мс (съедает быстрый набор), у другого 28 мс —
для этой клавиатуры мало (дребезг до 31 мс), а обрыв удержания не лечит вообще ни один из них.

Пришлось сначала **измерить** клавиатуру, а потом настроить фильтр ровно по цифрам. Этот
репозиторий — тот же замер, упакованный так, чтобы им мог воспользоваться кто угодно.

### Что проверяется

| Дефект | Как это ощущается | Что делают |
|---|---|---|
| Дребезг после отпускания | одна клавиша — два символа, `thiss` | гасят ложное нажатие сразу после отпускания |
| Обрыв удержания | зажатая `W`/`S` перестаёт работать, рвётся `Ctrl` | придерживают отпускание и отменяют его, если следом пришло нажатие |
| Двойной контакт | два нажатия без отпускания | гасят повторное нажатие |

Второй дефект не лечит большинство инструментов — поэтому в калибраторе есть задание с удержаниями.

### Установка: выбери один из двух архивов

На странице [Releases](../../releases/latest) лежат два архива. Они делают одно и то же — разница
только в том, нужен ли Python.

| Архив | Бери, если | Что внутри | Что нужно на компьютере |
|---|---|---|---|
| **`chatter-calibrator-windows.zip`** (~11 МБ) | не хочешь ничего устанавливать | готовая программа `chatter-calibrator.exe` + ярлык запуска | ничего |
| **`chatter-calibrator-source.zip`** (~40 КБ) | Python 3.9+ уже стоит или хочешь видеть код | те же файлы исходниками + тесты | Python 3.9+ |

**Шаги одинаковые для любого архива:**

1. Скачай выбранный архив.
2. Распакуй его **целиком** в любую папку (правый клик → «Извлечь всё»). Не запускай файл прямо
   из архива.
3. Запусти **`Запуск калибратора.cmd`** — откроется окно калибратора.
4. Если Windows покажет синее окно «Windows защитила ваш компьютер» — нажми **«Подробнее»**, затем
   **«Выполнить всё равно»**. Это бывает только с архивом, где exe.
5. Дальше всё в окне: выбор языка → «Начать замер» → три задания → «Сохранить конфиг».

Лаунчер сам разберётся: если рядом лежит `chatter-calibrator.exe`, он запустит его; если exe нет,
найдёт установленный Python и запустит исходную версию.

> Тот же калибратор можно гонять из консоли: `python chatter_cal.py --measure 65 --emit kcb --emit-out config.txt`
> (остальные ключи — `--help`).

### Как пользоваться

1. При первом запуске выбери язык — **Русский** или **English**. Поменять можно в любой момент
   кнопкой в правом верхнем углу, выбор запоминается.
2. Выбери длительность (65 секунд хватает) и нажми **«Начать замер»**.
3. Выполни три задания: обычный текст → повторы одной буквы → **удержания** (`W`, `S`, `A`, `D`
   зажать на секунду, отпустить, по три раза). Третье задание не пропускай — без него обрыв
   удержания не проявится.
4. В отчёте посмотри вердикты по клавишам и сохрани конфиг для своего фильтра кнопкой внизу.

Не переключайся во время замера в окна, запущенные **от имени администратора**: ввод в них не
виден ни одному такому инструменту, и замер получится пустым.

### Куда положить конфиг

**Keyboard Chatter Blocker** — файл `config.txt` рядом с `KeyboardChatterBlocker.exe`:

```text
measure_from: Release
global_chatter: 40
key.S: 40
key.Q: 35
```

**G915-Stutter-Fix** — файл `config.json` рядом с `KeyboardRepeatFilter.exe`. Калибратор
дописывает свои цифры в существующий файл, прежние настройки не теряются:

```json
{
  "FilterMode": "BlockRelease",
  "MinRepeatIntervalMs": 40.0,
  "PerKeyMinRepeatIntervalMs": { "S": 40.0, "Q": 35.0 }
}
```

### Как выбираются пороги

1. Ложное нажатие считается дребезгом, если пришло раньше **100 мс** после отпускания.
2. Двойной контакт без отпускания (зазор меньше 20 мс) — тоже дребезг.
3. Окно = **максимальный дребезг + 4 мс**, в границах **28–45 мс** — так, чтобы окно оставалось меньше паузы быстрого честного повтора (у быстрой печати она около 32 мс).
4. Придержка отпускания = **0.6 × окна**, в границах **15–25 мс**.
5. Клавиша, на которой меньше **20 нажатий**, не трогается — цифр для решения нет.
6. В отчёте всегда печатается **самый быстрый честный повтор**. Если он близко к окну — окно
   применять нельзя, клавиатуре нужен новый переключатель, а не фильтр построже.

### Предупреждение SmartScreen (только для архива с exe)

Программа не подписана платным сертификатом, поэтому Windows может один раз показать синее окно
«Windows защитила ваш компьютер» или «Неизвестный издатель». Это не вирус: так Windows
обращается с любым новым и неподписанным файлом.

1. Нажми **«Подробнее»** (More info).
2. Затем **«Выполнить всё равно»** (Run anyway).

**Как убедиться, что файл не подменён:** рядом с архивом в релизе лежит `SHA256SUMS.txt`. Сравни
хэш скачанного архива с тем, что в файле:

```powershell
Get-FileHash .\chatter-calibrator-windows.zip -Algorithm SHA256
```

Если хэши совпали — это ровно тот архив, который собрал CI из этого репозитория. Как получить
подпись (и почему для жителя России это почти нереально) — в [docs/CODE-SIGNING.md](docs/CODE-SIGNING.md).

### Ограничения, честно

* Калибратор **ничего не фильтрует** — это измерительный прибор и генератор конфигов.
* Ввод в окна **от администратора** такому хуку не виден.
* Синтетический ввод (RDP, макросы, расширялки текста) игнорируется — замер по удалённому
  рабочему столу недействителен.
* Игры на Raw Input и kernel-античиты не видят **любой** user-mode фильтр — это не лечится здесь.
* Одна клавиатура за раз, без профилей по приложениям.
* Пороги считаются по замеру в минуту; если переключатель изнашивается дальше — перемеряй.

---

## English

### Why it exists: a Logitech G915 X

Out of the box, `S` and `Q` produced **a phantom press 13–31 ms after a release**, and `S` also
**dropped holds** — a held key let go by itself, with a new press arriving 20 ms later. Typing gave
`thiss` instead of `this`, games gave "why won't he run", shortcuts gave a `Ctrl` that released
itself.

Off-the-shelf filters did not fit: one defaults to a global 100 ms window (eats fast typing), the
other to 28 ms (not enough here — chatter went up to 31 ms), and neither fixes a hold dropout.

So the keyboard had to be **measured** first, and the filter configured from those numbers. This
repository is the same measurement, packaged for anyone.

### What it measures

| Defect | How it feels | What helps |
|---|---|---|
| Chatter after release | one key, two characters — `thiss` | drop the phantom press right after a release |
| Hold dropout | a held `W`/`S` stops; a held `Ctrl` breaks | hold the release for a few ms and cancel it if a press follows |
| Contact double-bounce | two presses without a release | drop the duplicate press |

Most tools only fix the first one, which is why the tool has a dedicated hold task.

### Install: pick one of two archives

The [Releases](../../releases/latest) page ships two archives. They do the same thing — the only
difference is whether Python is required.

| Archive | Pick it if | Inside | Needs on the machine |
|---|---|---|---|
| **`chatter-calibrator-windows.zip`** (~11 MB) | you do not want to install anything | ready-made `chatter-calibrator.exe` + launcher | nothing |
| **`chatter-calibrator-source.zip`** (~40 KB) | you already have Python 3.9+, or want to read the code | the same files as sources + tests | Python 3.9+ |

**The steps are the same for both:**

1. Download the archive you picked.
2. Unpack it **entirely** into any folder (right click → Extract All). Do not run files straight from
   the archive.
3. Run **`Запуск калибратора.cmd`** — the calibrator window opens.
4. If Windows shows the blue "Windows protected your PC" prompt — click **More info**, then
   **Run anyway**. This only happens with the exe archive.
5. Everything else is inside the window: pick a language → Start measurement → three tasks →
   Save config.

The launcher decides by itself: if `chatter-calibrator.exe` sits next to it, it runs that; otherwise
it finds the installed Python and runs the source version.

> The same tool works from the console: `python chatter_cal.py --measure 65 --emit g915 --emit-out config.json`
> (see `--help`).

### Usage

1. First launch asks for the language — **Russian** or **English**; it is remembered and can be
   switched any time with the buttons in the top right corner.
2. Pick a duration (65 seconds is enough) and press **Start measurement**.
3. Do three tasks: plain text → one-letter blocks → **holds** (`W`, `S`, `A`, `D` held for a second,
   released, three times each). The hold task is what exposes dropouts.
4. Read the per-key verdicts and save the config for your filter with the buttons below.

Do not switch to **administrator** windows during the measurement: input there is invisible to any
user-mode tool, and the result will be empty.

### Where the config goes

**Keyboard Chatter Blocker** — `config.txt` next to `KeyboardChatterBlocker.exe`:

```text
measure_from: Release
global_chatter: 40
key.S: 40
```

**G915-Stutter-Fix** — `config.json` next to `KeyboardRepeatFilter.exe`; the tool merges into the
existing file and keeps your other settings:

```json
{ "FilterMode": "BlockRelease", "MinRepeatIntervalMs": 40.0,
  "PerKeyMinRepeatIntervalMs": { "S": 40.0 } }
```

### How the thresholds are chosen

1. A phantom press counts as chatter when it arrives within **100 ms** of a release.
2. Presses during a hold never count, so OS auto-repeat (~33 ms) is not mistaken for chatter.
3. Window = **largest chatter gap + 4 ms**, clamped to **28–45 ms** — narrow enough to stay below fast honest retaps (about 32 ms when typing quickly).
4. Release hold = **0.6 × window**, clamped to **15–25 ms**.
5. A key with fewer than **20 presses** is left alone.
6. The report prints the **narrowest honest repeat**: if it is close to a window, do not apply that
   window — the switch needs replacing, not tighter filtering.

### SmartScreen warning (exe archive only)

The executable is not signed with a paid certificate, so Windows may show the blue "Windows
protected your PC" / "Unknown publisher" prompt once. It is not a virus: this is how Windows treats
any new, unsigned file.

1. Click **More info**.
2. Click **Run anyway**.

**To be sure the file was not tampered with**, the release ships `SHA256SUMS.txt`. Compare hashes:

```powershell
Get-FileHash .\chatter-calibrator-windows.zip -Algorithm SHA256
```

Matching hashes mean the archive is exactly the one CI built from this repository. How to get a real
signature (and why it is nearly impossible from Russia) — see
[docs/CODE-SIGNING.md](docs/CODE-SIGNING.md).

### Limitations

* It does not filter anything: a measuring device plus a config generator.
* Input aimed at administrator windows is invisible.
* Injected input (RDP, macros, expanders) is ignored, so remote sessions are not measurable.
* Raw Input games and kernel anti-cheat are blind to **any** user-mode filter.
* One keyboard at a time, no per-application profiles.
* Thresholds come from a one-minute sample; remeasure if the switch keeps wearing.

---

## Благодарности существующим фильтрам / Thanks to the existing filters

Калибратор **не заменяет** эти программы — он готовит для них цифры. Без них этого репозитория не
было бы. / This tool does **not** replace these projects — it prepares numbers for them.

* **[Keyboard Chatter Blocker](https://github.com/FreneticLLC/KeyboardChatterBlocker)** (MIT) — the
  mature, most widely used Windows chatter filter: per-key thresholds, measurement modes,
  auto-disable per program. The per-key idea and the `config.txt` format come from here, and its
  open issue #12 ("a held WASD key stops registering in games") pointed out that the *release* is a
  separate problem that needs a different treatment.
* **[G915-Stutter-Fix](https://github.com/lucduguaysita/G915-Stutter-Fix)** (MIT) — a project born
  from the very same G915/G915X trouble: two modes (`BlockRepress` / `BlockRelease`), careful scan
  code handling (otherwise games lose keys) and a heatmap over a keyboard photo. Its "protect held
  keys" model confirmed the approach, and this tool writes its `config.json`.
* **ZoserLock/keyboard-unchatter** — the first project whose README said plainly that the key-up can
  be lost in games and that the user-mode method is not fully solvable. That honesty saved us time.

## Лицензия / License

MIT — см. [LICENSE](LICENSE).
