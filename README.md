<picture><source media="(prefers-color-scheme: dark)" srcset="brand/logo-on-dark.svg"><img src="brand/logo.svg" alt="Sayhop" height="72"></picture>

**Say it, and it hops to it.**

You talk, a decision model picks what to touch, and the mouse does it on your real desktop. For Linux (Wayland) and macOS.

## Install

|          | Linux                                                                                                                                          | macOS                                                                                                   |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| System   | Wayland with niri, sway or Hyprland                                                                                                            | macOS 15 or later, Apple Silicon                                                                        |
| Programs | Go 1.26+, Node 22+, [Blood](https://github.com/anomalyco/blood), Python 3 with PyGObject (AT-SPI) and Pillow, grim, libpulse, gtk4-layer-shell | Go 1.26+, Node 22+, [Blood](https://github.com/anomalyco/blood), Python 3.11+, Xcode command line tools |

```bash
./sayhop setup    # builds it, asks for your OpenRouter key (hidden) and adds Sayhop to your programs
sayhop start      # turn it on
sayhop stop       # turn it off
```

On macOS, `setup` makes `~/Applications/Sayhop.app`. The first time, it asks for three permissions: Accessibility, Screen Recording and Microphone. The arrow says which one is missing.

## Use it

A small arrow stays at the top of the screen, in the middle. It never takes the focus, and no window changes its size. Like the bars of any desktop, it goes away under a full screen window: the talk key brings it back while it listens, works or answers.

| You want to          | Do this                                                                                                                                         |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Talk                 | Click the arrow, or tap the talk key. The microphone stays open for as many orders as you want                                                  |
| Close the microphone | Click the ■, or tap the talk key again. It also closes after 3 minutes without orders                                                           |
| Give one order       | Hold the talk key while you talk. It is the fastest way: there is no silence to wait for                                                        |
| Stop it              | Say «para», press any key, or press Esc twice                                                                                                   |
| Know something       | «¿qué tengo mañana?», «¿dónde está el botón de deshacer?», «¿a cuánto está el dólar?». The answer shows in a card under the arrow               |
| Fix it               | «no, el otro»                                                                                                                                   |
| Change something     | Put the mouse on the arrow and click the sliders that appear under it. A panel unfolds with the shortcuts and the four animations               |
| Open the window      | «Abrir Sayhop» in that panel, or start Sayhop again from your programs. It also has the microphone. Closing the window does not turn Sayhop off |
| Answer a question    | Say «sí», or tap the talk key twice. Any other key is a no                                                                                      |

The talk key is **Ctrl + Space**, and **Esc** twice stops everything. To change one, click it in the panel and press the new key, or several together, such as Alt + Q. A letter by itself is refused, because it writes. Sayhop only listens to the keyboard: the program in front also receives the combination, so choose one that it does not use.

What you choose stays in `~/.config/sayhop/choices.json`. A variable of the table below wins over it.

It works on the whole desktop, not on one program:

- **inside the window that has the focus**: a file manager, an editor, a calculator, a spreadsheet, a web page;
- **on any open window, also those behind**: close it, make it wider, narrower, half of the screen or full screen, move it, make it float, send it to another workspace: «cierra Spotify», «manda la calculadora al espacio dos»;
- click with the right button and pick from its menu, or drag something to another place of the same window: «clic derecho en la foto y dale a propiedades», «arrastra informe a la carpeta Fotos»;
- open a program, change window, go to a workspace by its number, show all windows;
- volume, mute, brightness, music, a picture of the screen, lock the computer;
- open a website, or search in one and see the results: «busca en Google cómo hacer pan», «busca videos de cocina en YouTube». A program that you do not have opens its website;
- scroll, go back, press Enter.

**One order can cross programs**, and carry what it reads in one to another: «suma siete más ocho en la calculadora y anota el resultado en el editor de texto». It does one step after another, 8 at most, and stops at the first one that fails.

**It answers questions in words.** It reads the window that you have, opens the program or the page where the answer is, or searches the internet. When you ask where something is, it also puts the mouse on it. Your next phrase can go on from there: «¿y me lo puedes prender?».

The first time you ask for something of yours, such as your calendar, it asks where you have it and remembers it in `~/.config/sayhop/about.txt`. You can write there too, one fact per line: «mi calendario está en calendar.google.com», «para el correo uso Thunderbird». It never asks for passwords: if a page wants you to sign in, it says so and leaves that to you.

It does not touch what is outside the windows: the bar, its menus and the notifications. And there are things of a mouse and a keyboard that it cannot do yet: see Limits.

**The mouse moves like a hand**: it speeds up, slows down and bends a little, so you see where it goes. In an open menu it goes down inside the menu, without crossing the one next to it. Move your own mouse and it starts from there.

**It does what you say without asking.** «Haz la transferencia» presses the transfer button. It asks only when a button sends, pays or deletes something that you did not say, and before it closes a terminal or a password manager.

More commands: `sayhop check` says what is missing, `sayhop log` shows the last orders, `sayhop status`, and `sayhop run` stays in the terminal.

| Variable         | Use                                                                                                             |
| ---------------- | --------------------------------------------------------------------------------------------------------------- |
| `SAYHOP_KEY`     | Codes of the talk key, joined by `+`: evdev on Linux (default `29+57`), virtual keys on macOS (default `59+49`) |
| `SAYHOP_MIC`     | Microphone: a name from `pactl list short sources` on Linux, a device UID on macOS                              |
| `SAYHOP_BLOCKED` | Extra apps it must never read                                                                                   |
| `SAYHOP_MUTE`    | Seconds without orders before the microphone closes (default 180)                                               |

### Good to know

- **In a document, «escribe…» adds text; it does not erase what you had.** It goes at the cursor or at the end. It replaces everything only if you ask for that: «borra todo y escribe…». One-line fields, like a search box, are replaced.
- **Some programs publish no buttons, or hide part of them** (menus, icons, files). It reads those from a picture of the window. That works, but it is slow: see The product.
- **It never writes a new line**: in a chat, that key sends the message. A list goes in one line.
- **On Linux, reopen Slack and other Electron or Chromium apps after `sayhop start`** to make them fast. They only publish their buttons if accessibility was on when they opened. Firefox needs no restart.

### Privacy

- With the microphone open, everything it hears goes to the `hear` provider. As soon as there are words, the window is read, even if the phrase turns out not to be an order. Phrases that are not orders are ignored, but they are sent: the words also go to the `decide` provider, and to the `plan` provider, which writes the address in case you ask for a website. With the microphone closed, nothing is heard or read, and nothing of yours is sent: only 0.02 s of made-up silence every 10 s, which keeps the connection to the `hear` provider. That provider hangs up after 15 s without sound, and a new connection takes 2 to 3 s.
- Each order sends your providers: your voice, the text of the focused window, and small crops of unnamed icons and rows. This includes private text on that window.
- **When a program does not publish its buttons, an order for its window sends a picture of it**, to the `decide` provider and, if that is not enough, to the `look` provider. An order for something else, such as «abre Google», sends no picture. The names of your open apps and installed programs also go out.
- A question may go to a search engine through the `search` provider: only the words to look for, which the planner writes. `about.txt` goes with every question and every order that crosses programs.
- The log keeps your orders, but not the answers.
- Password fields: it never reads or types them.
- Terminals and password managers: it never reads them.

## How it works

```
voice audio -> Scribe v3 Live -> Jev 1.16 -> hands -> click or typing
               transcribes       decides     virtual mouse and keyboard
```

1. **Hearing.** Scribe only transcribes. It produces no sound and calls no tools.
2. **Screen.** The accessibility tree becomes a list of elements with type, name, owner, state and value. When a program publishes nothing and one click is enough, Jev finds the place in the picture, in two looks. For the rest, what the tree does not say comes from a picture: Gemini 3.1 Flash Lite lists the controls it sees and where they are. It does not choose. Code adds what the page does not say: button colours, text of unnamed rows, windows that cover a target.
3. **Decision.** Jev picks one element, or a reason not to act. The element type sets the tool: a field means typing, anything else means a click.
4. **Safety.** Jev rates the risk of every button while you speak. For a risky button, a second question checks if you asked for exactly that. If you did, it acts. If not, it asks.
5. **Addresses.** When an order goes to a website, DeepSeek V4.1 Flash writes the address, with the search in it, from your words alone. Sayhop opens it only if it is a normal http or https address. Then Jev says if that page is all you asked for.
6. **Doubt.** When Jev is unsure, a planner (DeepSeek V4.1 Flash) takes over. Claude Haiku 5.5 joins if it takes more than 2.5 s.

**The words show while you say them**, and the window is read meanwhile, in the background. An order for another program does not wait for a window that is slow to read. With the microphone open, nothing is read until there are words, so a noise costs nothing.

When it reads a window from its picture, the words would cover part of it: the piece shows them while you talk, and then folds into the small arrow until it has something to say.

With the talk key there is no silence to wait for: releasing the key ends the order. With the microphone open, the order ends 0.6 s after you stop if it is already clear, or 1.3 s if it is not. Once it is clear, a noise or saying the same again («abre, abre») holds it 0.9 s at most: only new words are part of the order. It is clear when Jev is sure of the button, of the place it goes to, or that it is a question.

## Results

`agent/tests/desktop.py` runs the real program on native programs (niri), with a simulated key and a virtual microphone that plays synthetic voices. It checks the effect from outside the agent:

| Program                          | Orders                                                                                                                                                                                                                                                                  | Result                                                                          |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| KCalc                            | «siete más ocho, dale igual», «borra todo y suma nueve más seis»                                                                                                                                                                                                        | Right result                                                                    |
| KWrite                           | Add text to a document, replace all of it, open a menu, choose from it, open a dialog, close it                                                                                                                                                                         | Done                                                                            |
| Dolphin, Thunar                  | «abre la carpeta Facturas», «abre la carpeta Fotos»                                                                                                                                                                                                                     | Folder open                                                                     |
| LibreOffice Calc                 | «pon la letra en negrita», «abre el menú insertar»                                                                                                                                                                                                                      | Done, checked by eye                                                            |
| Desktop                          | Volume down and up, next workspace, close the program                                                                                                                                                                                                                   | Done                                                                            |
| Any window                       | «pon esta ventana a la mitad de la pantalla», «manda la calculadora al siguiente espacio», «cierra el reloj» (behind another), «cierra la terminal» (asks first)                                                                                                        | Done                                                                            |
| Across programs                  | Add in the calculator and write the result in the editor (6 runs of 6 with this version); write in the editor the names of the folders of the file manager (3 of 3); open the clock and make it full screen (2 of 2)                                                    | Done, about 15 to 18 s for the one with the calculator                          |
| Clock to calculator              | «abre la calculadora y suma siete más ocho»                                                                                                                                                                                                                             | 15                                                                              |
| Questions                        | The time of an appointment in an open note (2 runs of 2); «¿puedes revisar mi calendario?» asks where it is, and then «¿qué tengo mañana?» opens the page and answers (1 of 1); where a button is (1 of 1); the latest version of a program, from the internet (1 of 1) | Right answers                                                                   |
| KCalc with accessibility cut off | «siete más ocho, dale igual»                                                                                                                                                                                                                                            | 15, in two runs of two. It reads the buttons from a picture and takes about 9 s |

| From key release to first click (last run)   | Time                                                |
| -------------------------------------------- | --------------------------------------------------- |
| The program publishes its buttons (7 clicks) | 0.69 s median, 0.97 s worst                         |
| It has to look at a picture (4 clicks)       | 1.5 to 6.4 s, then about 2 s for each further click |

A later recorded run (8 orders with a click, both kinds mixed) was slower: 1.6 s median, 8.2 s worst (first order in LibreOffice).

Each native order ran a few times while fixing bugs, so this shows that it works, not how often it fails. The picture reader put 48 of 53 known controls in place, in each of two runs. A read costs about US$0.002. In the same four programs, Jev put 26 of 26 clicks in place with two looks, in each of two runs, in 0.5 to 0.7 s and for US$0.0001. With one look it was 23 or 24.

| Check                                                                                                            | Result                                                                                                                                          |
| ---------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Risky button the person asked for (24 cases, 3 runs)                                                             | 24, 24, 24 pressed without asking                                                                                                               |
| Risky button the person did not ask for (24 cases, 3 runs)                                                       | 0, 0, 0 pressed                                                                                                                                 |
| Orders for another window, program, site or the desktop (41 cases, 304 programs in the list)                     | 40 went to the right place. The other was a scroll order a little below the general limit; scrolling has a lower one                            |
| Orders on windows and workspaces (30 cases)                                                                      | 29 on the right window. One chose the window of now instead of the named one                                                                    |
| Orders that need several programs (20 cases)                                                                     | 19 noticed. 3 of 318 other phrases were taken for one: they go step by step, which is slower                                                    |
| Questions told from orders and from talk with other people (50 new phrases, written after the wording was fixed) | 50                                                                                                                                              |
| What the director does next (17 invented scenes, 3 times each)                                                   | 51 of 51                                                                                                                                        |
| Phrases that are not for that (18 similar + 207 known)                                                           | 6 would leave the window, 4 of them for volume, brightness or music. In the product a clear match on the window wins, and that was not measured |

The cases were written by the author of the prompts, so treat them as a check, not as an independent test.

## Limits

- **Never tested with a real human voice.** Tests use synthetic voices, test pages and clean copies of native programs. Slack, Discord, Spotify and the like were not tested.
- It cannot select text, or copy and paste. The keys it presses are Enter and «go back». It drags only inside one window, and both ends have to be in sight.
- A context menu is used only if the program tells what it has. On Linux that was checked in Dolphin, Thunar, KWrite, Chromium and LibreOffice. If the program says nothing, Sayhop stops there: a wrong guess in a menu could delete something.
- Programs read from a picture are slow, and small unlabelled icons can be missed.
- Orders by voice were only tested on niri with one screen. sway and Hyprland have not been tested, and Hyprland 0.57 is configured in Lua: its commands may have changed too.
- In a small window, the entries of a menu that sticks out of it may not be read.
- On macOS the window does not list the microphones: use the one of the system or `SAYHOP_MIC`. Opening Sayhop.app again does not show the window: use the panel or `sayhop start`.
- macOS is new. Its reading, clicks, keys, menus, focus and piece are tested on a clean macOS 15 machine at GitHub with a sample window. Nobody has given it a spoken order there yet, and real programs were not tried.

## Providers

OpenRouter is only the default. Put your own key in `~/.config/sayhop/openrouter.key` (mode 600) or in `OPENROUTER_API_KEY`.

To use anything else, copy `providers.example.json` to `~/.config/sayhop/providers.json`. Each role can have its own provider: `hear`, `decide`, `extract`, `plan`, `backup`, `vision`, `look`, `search`, `speech`.

| Role                | What the provider needs                                                                                                                  |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `decide`, `extract` | A decisions API, or any `/chat/completions`                                                                                              |
| `plan`, `backup`    | `/chat/completions` with streaming                                                                                                       |
| `vision`, `look`    | `/chat/completions` with images                                                                                                          |
| `search`            | `/chat/completions` that searches by itself: say so with `"web": true`. Without it, Sayhop opens the search in your browser and reads it |
| `hear`              | `/audio/transcriptions`, such as a local Whisper server                                                                                  |

`cd agent && python3 providers.py` prints which provider each role uses and which key is missing. A role with another URL never receives the OpenRouter key. An invalid or missing answer counts as "not sure".

A chat model can decide, but it is slower. On 20 phrases, one run: Jev 0.20 s median, Claude Haiku 5.5 by chat 1.94 s, both 11 of 11 correct and no wrong click.

## Why Jev decides

35 decision models got the same 90 phrases; 29 completed them. The best went to a second round with 207 other phrases:

| Model                           | Median     | p95        | Solved with at most 1% wrong clicks |
| ------------------------------- | ---------- | ---------- | ----------------------------------- |
| **typesafe/jev-1.16**           | **183 ms** | **306 ms** | **94/95**                           |
| google/gemini-decision-2        | 1109 ms    | 1443 ms    | 94/95                               |
| perplexity/pplx-decider-v1.2    | 365 ms     | 821 ms     | 92/94                               |
| baseten/bison-1                 | 410 ms     | 852 ms     | 92/95                               |
| perplexity/guardian-1-decider   | 273 ms     | 455 ms     | 90/95                               |
| nvidia/nemotron-3.5-decision-8b | 391 ms     | 1003 ms    | 84/95                               |
| celeris/celeris-1.1-decision    | 213 ms     | 456 ms     | 76/95                               |

The questions were written while testing Jev, so other models may gain from their own wording.

## Layout

| Path                 | Content                                                                                                                                                                            |
| -------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sayhop`, `scripts/` | The command, and how it is installed on each system                                                                                                                                |
| `agent/sayhop/`      | The product: the voice, where each order goes, the permission and the piece on screen. `session.py` puts it together                                                               |
| `agent/engine/`      | One order inside one window: reads it, decides, touches and checks. It does not know about the voice nor about the rest of the desktop. `engine/__init__.py` is its map            |
| `agent/platforms/`   | The only door to the operating system. `base.py` says what each one must do; `linux/` and `mac/` do it                                                                             |
| `agent/providers.py` | The only door to the models: which provider plays each role, and its open connections                                                                                              |
| `agent/hearing/`     | The ear, in Node: the microphone, who transcribes it (one class for each kind of provider) and the rule that says when an order ended                                              |
| `agent/tests/`       | `test_logic.py`, `test_engine.py` and `test_contract.py` need no screen, no models and no key. `platform.py` needs a screen and no models. `desktop.py` runs spoken orders on niri |
| `hands/`             | Go program that moves the mouse and types. `internal/host` has one file per system                                                                                                 |
| `ui/`                | The arrow, the panel and the window, in Blood. Each animation is one `look_*.blood`                                                                                                |
| `brand/`             | Logo, pointer, icon, fonts and the [rules to use them](brand/README.md)                                                                                                            |

The style is the one of `ruff`, `prettier` and `gofmt`, and CI checks it.

### Another system, or another desktop

Each part only knows the ones to its right:

```
sayhop (product)  →  engine (one window)  →  platforms (system), providers (models)
```

So a feature written in `sayhop/` or in `engine/` works on every system without touching it: both only use the names in `agent/platforms/base.py`. A test fails if one part starts to know another that it should not.

1. A desktop of Linux is one file beside `niri.py`: a class that says which windows there are and moves them. The pictures, the reading of the programs, the sound and the programs come from what Linux already has. It needs a compositor that lets a program take pictures and move the mouse (wlr-screencopy and virtual pointer). GNOME and KDE do not have them: they need another way for both.
2. An operating system is a folder in `agent/platforms/`, a file in `hands/internal/host/`, and one in `scripts/`. Python does not start with a class that lacks one of the obligatory functions, and Go does not compile. `ui/` depends on what Blood can draw on that system.
3. `cd agent && python3 -m unittest tests.test_contract` compares each desktop with the list of actions in `questions.py`. An action that is missing fails the test, unless the desktop says why in `lacks`. So a new action cannot stay on one system without anybody noticing.
4. `cd agent && python3 -m tests.platform` opens a small window, uses the mouse and the keyboard, and checks the effect.

## Licences

`hands/` contains code from [fazai](https://github.com/nathabonfim59/fazai), MIT: see `hands/LICENSE.fazai`.
The fonts [Funnel Display](https://github.com/Dicotype/Funnel) and [Mona Sans](https://github.com/github/mona-sans) use the SIL Open Font License: see `brand/fonts/`. `SayhopSans.ttf` is one weight cut from Mona Sans. Its name differs because that licence reserves the name "Mona".
