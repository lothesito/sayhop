<picture><source media="(prefers-color-scheme: dark)" srcset="brand/logo-on-dark.svg"><img src="brand/logo.svg" alt="Sayhop" height="72"></picture>

**Say it, and it hops to it.**

You talk, a decision model picks what to touch, and the mouse does it on your real desktop. For macOS and Linux (Wayland), in English and in Spanish.

**It is young.** One person uses it, on Linux. On macOS it is built and tested by machines, but nobody has given it a spoken order yet: if you try it there, [tell us](https://github.com/lothesito/sayhop/issues) how it went. [Limits](#limits) says what it cannot do.

## Install

You need a key of [OpenRouter](https://openrouter.ai/keys), or [any other provider](#providers). The models run there, not on your computer, and you pay for what you use.

### With your coding agent

It installs what is missing, connects the models that you have, and checks each step. Paste this in Claude Code, Codex, Cursor or any other:

> Clone https://github.com/lothesito/sayhop and set up Sayhop on this computer. Follow its AGENTS.md from the first step to the last, tell me what you are going to install before you do it, and stop only for what a person has to do.

You do three things yourself: type your password if the system asks for it, paste your key in your own terminal, and allow three permissions on macOS.

### By hand

| | macOS | Linux |
|---|---|---|
| System | macOS 15 or later, Apple Silicon | Wayland with niri, sway or Hyprland |
| Tools | Xcode command line tools, Go 1.26+, Node 22+, Python 3.11+, [Blood](https://github.com/anomalyco/blood) | Go 1.26+, Node 22+, [Blood](https://github.com/anomalyco/blood), Python 3.11+ with PyGObject (AT-SPI) and Pillow, grim, libpulse, gtk4-layer-shell |

```bash
git clone https://github.com/lothesito/sayhop && cd sayhop    # keep this folder: Sayhop runs from it
./sayhop setup    # lists what is missing and how to get it. Then it builds, asks for your OpenRouter key (hidden) and adds Sayhop to your programs
sayhop start      # turn it on
sayhop stop       # turn it off
```

On macOS, `setup` makes `~/Applications/Sayhop.app`. The first time, it asks for three permissions: Accessibility, Screen Recording and Microphone. The arrow says which one is missing.

## Use it

A small arrow stays at the top of the screen, in the middle. It never takes the focus, and no window changes its size. Like the bars of any desktop, it goes away under a full screen window: the talk key brings it back while it listens, works or answers.

| You want to | Do this |
|---|---|
| Talk | Click the arrow, or tap the talk key. The microphone stays open for as many orders as you want |
| Close the microphone | Click the ■, or tap the talk key again. It also closes after 3 minutes without orders |
| Give one order | Hold the talk key while you talk. It is the fastest way: there is no silence to wait for |
| Stop it | Say «stop», press any key, or press Esc twice |
| Ask for something else while it works | Say it. It leaves what it was doing and does that. «and…», «also» or «then» wait for it to end. What you say to somebody else changes nothing |
| Know something | «what do I have tomorrow?», «where is the undo button?», «how much is a dollar in pesos?». The answer shows in a card under the arrow |
| Fix it | «no, the other one» |
| Change something | Put the mouse on the arrow and click the sliders that appear under it. A panel unfolds with the shortcuts and the four animations |
| Open the window | «Open Sayhop» in that panel, or start Sayhop again from your programs. It also has the microphone and the language. Closing it does not turn Sayhop off |
| Answer a question | Say «yes», or tap the talk key twice. Any other key is a no |

<img src="brand/windows.png" alt="The three shapes of the window: a sentence, an index and a world" width="100%">

The window has three shapes, and the three signs at its top right corner change it:

- **a sentence** that says how Sayhop works: click a word to change it;
- **an index** with four big words: voice, keys, motion and language;
- **a world**: the animation that you chose, as big as the window. Click it to talk.

All three have the same choices, and the window keeps the one that you leave. It is still unless Sayhop listens or works, or the mouse is on an animation.

The talk key is **Ctrl + Space**, and **Esc** twice stops everything. To change one, click it in the panel or in the window and press the new key, or several together, such as Alt + Q. A letter by itself is refused, because it writes. Sayhop only listens to the keyboard: the program in front also receives the combination, so choose one that it does not use.

What you choose stays in `~/.config/sayhop/choices.json`. A variable of the table below wins over it.

It works on the whole desktop, not on one program:

- **inside the window that has the focus**: a file manager, an editor, a calculator, a spreadsheet, a web page;
- **on any open window, also those behind**: close it, make it wider, narrower, half of the screen or full screen, move it, make it float, send it to another workspace: «close Spotify», «send the calculator to workspace two»;
- click with the right button and pick from its menu, or drag something to another place of the same window: «right click the photo and choose properties», «drag report to the Photos folder»;
- open a program, change window, go to a workspace by its number, show all windows;
- volume, mute, brightness, music, a picture of the screen, lock the computer;
- open a website, or search in one and see the results: «search Google for how to bake bread», «search for cooking videos on YouTube». A program that you do not have opens its website;
- scroll, go back, press Enter.

**One order can cross programs**, and carry what it reads in one to another: «add seven plus eight in the calculator and write the result in the text editor». It does one step after another, 8 at most, and stops at the first one that fails.

**It answers questions in words.** It reads the window that you have, opens the program or the page where the answer is, or searches the internet. When you ask where something is, it also puts the mouse on it. Your next phrase can go on from there: «and can you turn it on for me?».

The first time you ask for something of yours, such as your calendar, it asks where you have it and remembers it in `~/.config/sayhop/about.txt`. You can write there too, one fact per line: «my calendar is at calendar.google.com», «for e-mail I use Thunderbird». It never asks for passwords: if a page wants you to sign in, it says so and leaves that to you.

It does not touch what is outside the windows: the bar, its menus and the notifications. And there are things of a mouse and a keyboard that it cannot do yet: see Limits.

**The mouse moves like a hand**: it speeds up, slows down and bends a little, so you see where it goes. In an open menu it goes down inside the menu, without crossing the one next to it. Move your own mouse and it starts from there.

**It does what you say without asking.** «Make the transfer» presses the transfer button. It asks only when a button sends, pays or deletes something that you did not say, and before it closes a terminal or a password manager. For a message, it also compares what it wrote, and to whom, with what you said.

More commands: `sayhop check` says what is missing, `sayhop log` shows the last orders, `sayhop status`, and `sayhop run` stays in the terminal.

| Variable | Use |
|---|---|
| `SAYHOP_KEY` | Codes of the talk key, joined by `+`: evdev on Linux (default `29+57`), virtual keys on macOS (default `59+49`) |
| `SAYHOP_MIC` | Microphone: a name from `pactl list short sources` on Linux, a device UID on macOS |
| `SAYHOP_LANGUAGE` | `en` or `es`, instead of the one of the system |
| `SAYHOP_BLOCKED` | Extra apps it must never read |
| `SAYHOP_MUTE` | Seconds without orders before the microphone closes (default 180) |

### Languages

Sayhop speaks **English and Spanish**, and starts in the one of your system. To choose another, open its window, or put `SAYHOP_LANGUAGE=es` in the environment. The change is immediate, and it changes everything that you read, and what the ear expects.

- The ear also understands other languages of the system, such as Portuguese or French, but the screens stay in English. Nobody has measured how well.
- The words to stop, to say yes, and to send or delete something work in both languages at any time.
- Your programs can be in one language and you in the other: «open the Settings menu» works in a program that says «Preferencias».

### Good to know

- **In a document, «type…» adds text; it does not erase what you had.** It goes at the cursor or at the end. It replaces everything only if you ask for that: «delete everything and type…». One-line fields, like a search box, are replaced.
- **Some programs publish no buttons, or hide part of them** (menus, icons, files). It reads those from a picture of the window. That works, but it is slow: see The product.
- **It never writes a new line**: in a chat, that key sends the message. A list goes in one line.
- **On Linux, reopen Slack and other Electron or Chromium apps after `sayhop start`** to make them fast. They only publish their buttons if accessibility was on when they opened. Firefox needs no restart. Quit them first: closing the window leaves some of them in the tray. Sayhop tells you once when restarting one would make it faster.
- **If what you ask for is already open in a tab, it goes to that tab** (Linux), also when the ear writes its name as it sounds: «open signals» is the tab of SigNoz. Name a browser, «open YouTube in Chromium», and it uses that one. Otherwise it uses the one in front, or your usual one.
- **It remembers the last three orders and how they ended**, so «no, not there, open it in Chromium» makes sense.

### Privacy

- With the microphone open, everything it hears goes to the `hear` provider. As soon as there are words, the window is read, even if the phrase turns out not to be an order. Phrases that are not orders are ignored, but they are sent, also while it works: the words also go to the `decide` provider, and to the `plan` provider, which writes the address in case you ask for a website. With the microphone closed, nothing is heard or read, and nothing of yours is sent: only 0.02 s of made-up silence every 10 s, which keeps the connection to the `hear` provider. That provider hangs up after 15 s without sound, and a new connection takes 2 to 3 s.
- Each order sends your providers: your voice, the text of the focused window, and small crops of unnamed icons and rows. This includes private text on that window.
- **When a program does not publish its buttons, an order for its window sends a picture of it**, to the `decide` provider and, if that is not enough, to the `look` provider. An order for something else, such as «open Google», sends no picture. The names of your open apps and installed programs also go out.
- **What you have in front helps to understand you.** The title of the focused window goes with each phrase to the `decide` provider. When you ask to open something and no installed program is clearly it, the titles of your open tabs go too, never their addresses. Titles of private browsing windows, terminals, password managers and the programs in `SAYHOP_BLOCKED` are not sent.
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
4. **Safety.** Jev rates the risk of every button while you speak. For a risky button, a second question checks if you asked for exactly that. It gets your words, the button, and what Sayhop wrote and in which field. If you did ask for it, it acts. If not, it asks.
5. **Addresses.** When an order goes to a website, DeepSeek V4.1 Flash writes the address, with the search in it, from your words alone. Sayhop opens it only if it is a normal http or https address. At the same time, Jev says if one of your open tabs is already what you asked for. If not, it says if that page is all of it.
6. **Doubt.** When Jev is unsure, a planner (DeepSeek V4.1 Flash) takes over. Claude Haiku 5.5 joins if it takes more than 2.5 s.

**The words show while you say them**, and the window is read meanwhile, in the background. An order for another program does not wait for a window that is slow to read. With the microphone open, nothing is read until there are words, so a noise costs nothing.

When it reads a window from its picture, the words would cover part of it: the piece shows them while you talk, and then folds into the small arrow until it has something to say.

With the talk key there is no silence to wait for: releasing the key ends the order. With the microphone open, the order ends 0.6 s after you stop if it is already clear, or 1.3 s if it is not. Once it is clear, a noise or saying the same again («open, open») holds it 0.9 s at most: only new words are part of the order. It is clear when Jev is sure of the button, of the place it goes to, or that it is a question.

**It also hears while it works.** Jev says what each phrase is: another order, and Sayhop leaves the one it was doing; something more, and it waits; or talk, and it is forgotten. A doubt waits. To leave an order takes about a second at most: nobody waits for the answer of a model that is not needed any more.

## How well it works

The same tests in both languages, with invented people, windows and programs. Many of these phrases were used to correct the questions, so expect less than this with yours.

| December 28, 2026 | English | Spanish |
|---|---|---|
| **By voice, in a niri desktop made for the test**: 55 orders to native programs and web pages, once each | 55 done | 52 done |
| Half of them ended in | 5.0 s | 4.7 s |
| The slowest one | 21 s | 39 s |
| **The questions to the models**: 344, three times each | 996 of 1032 right | 998 of 1032 right |
| **Send or delete**: does it ask when it has to, and only then? 84 orders, ten times each | 840 of 840 right | 840 of 840 right |
| Time to know where an order goes, half of them | 0.38 s | 0.34 s |

The time by voice goes from the end of the first words to the result. Opening a website takes about 1.6 s, a message in a chat 3 to 7 s, and an order that crosses two programs 11 to 21 s.

The three that went wrong in Spanish: the ear wrote «mola» for «hola» in two messages, and they were sent like that. And in a calculator that publishes no buttons, which is also the slowest one, it got the right sum but said that it had stopped.

**About sending, do not read 840 of 840 as never.** In other runs of the same orders, about 4 of each 1000 went wrong. Half of them only asked without need. The rest went ahead when they had to ask, such as «delete Thomas's chat» with the chat of Rosa in front.

The voices are synthetic and clear. With them the ear got 15 of 16 phrases right in each language. When it writes a word wrong, an order may fail or ask: «Sen Rosa Medina, hello», which was «Send Rosa Medina a hello», is sent about half of the times, and asks in the others.

What still fails almost every time:

- With no chat open, «tell Rosa I'm on my way» goes to the web instead of opening the chat program.
- «Open another WhatsApp tab», when there is one already.
- A program and a page in it, in that order: «go to Chromium, I want it to open Netflix».
- A name that the ear wrote as something very different: «open this cord» for Discord.

To repeat it: `agent/tests/README.md`.

## Limits

- **Hardly tested by people.** One person has used it for a few days, in Spanish. On the first day, an older version said that it did 16 of 29 orders. It has changed a lot since then, and nobody has counted again. The automatic tests use synthetic voices and clean copies of native programs, and there it does much better.
- It cannot select text, or copy and paste. The keys it presses are Enter and «go back». It drags only inside one window, and both ends have to be in sight.
- A context menu is used only if the program tells what it has. On Linux that was checked in Dolphin, Thunar, KWrite, Chromium and LibreOffice. If the program says nothing, Sayhop stops there: a wrong guess in a menu could delete something.
- Programs read from a picture are slow, and small unlabelled icons can be missed.
- Orders by voice were only tested on niri with one screen. sway and Hyprland have not been tested, and Hyprland 0.57 is configured in Lua: its commands may have changed too.
- In a small window, the entries of a menu that sticks out of it may not be read.
- On macOS the window does not list the microphones: use the one of the system or `SAYHOP_MIC`. Opening Sayhop.app again does not show the window: use the panel or `sayhop start`.
- On macOS it does not see the tabs of the browser: it always opens a new one.
- **macOS is new.** Each change is built and installed on a clean macOS 15 machine at GitHub, and its reading, clicks, keys, menus, focus and piece are tested there with a sample window. Nobody has given it a spoken order there yet, and real programs were not tried.

## Providers

OpenRouter is only the default. Put your own key in `~/.config/sayhop/openrouter.key` (mode 600) or in `OPENROUTER_API_KEY`.

**With any other provider, ask your coding agent**: «set up Sayhop with the models that I have». [`AGENTS.md`](AGENTS.md) tells it how, and `sayhop models` tells it if it did it right. By hand, copy `providers.example.json` to `~/.config/sayhop/providers.json`: the same file explains each field.

It takes the formats Chat Completions, Responses and Messages (Anthropic) for everything except the voice, which needs `/audio/transcriptions`, such as a local Whisper server. Each role can have its own provider: `hear`, `decide`, `extract`, `plan`, `backup`, `vision`, `look`, `search`.

```bash
sayhop models    # asks each model five times something with a known answer: does it work, is it right, how long does it take
```

A role with another URL never receives the OpenRouter key. An invalid or missing answer counts as "not sure". With a provider that has no live transcription, the words show when you stop talking, not while you talk. With one that has no decisions API, a click on a program that publishes no buttons always goes through the list of what is in the picture, which is slower.

A chat model can decide, but it is slower. Time to know where an order goes, on 24 invented phrases in Spanish, 3 times each: 0.42 s with the default (67 of 72 right), 1.02 s with Gemini 3.1 Flash Lite for everything (66), 3.31 s with Claude Haiku 5.5 for everything (67).

## Why Jev decides

35 decision models got the same 90 phrases, in Spanish; 29 completed them. The best went to a second round with 207 other phrases:

| Model | Median | p95 | Solved with at most 1% wrong clicks |
|---|---|---|---|
| **typesafe/jev-1.16** | **183 ms** | **306 ms** | **94/95** |
| google/gemini-decision-2 | 1109 ms | 1443 ms | 94/95 |
| perplexity/pplx-decider-v1.2 | 365 ms | 821 ms | 92/94 |
| baseten/bison-1 | 410 ms | 852 ms | 92/95 |
| perplexity/guardian-1-decider | 273 ms | 455 ms | 90/95 |
| nvidia/nemotron-3.5-decision-8b | 391 ms | 1003 ms | 84/95 |
| celeris/celeris-1.1-decision | 213 ms | 456 ms | 76/95 |

The questions were written while testing Jev, so other models may gain from their own wording.

## Layout

| Path | Content |
|---|---|
| `sayhop`, `scripts/` | The command, and how it is installed on each system |
| `agent/sayhop/` | The product: the voice, where each order goes, the permission and the piece on screen. `session.py` puts it together |
| `agent/engine/` | One order inside one window: reads it, decides, touches and checks. It does not know about the voice nor about the rest of the desktop. `engine/__init__.py` is its map |
| `agent/platforms/` | The only door to the operating system. `base.py` says what each one must do; `linux/` and `mac/` do it |
| `agent/providers.py` | The only door to the models: which provider plays each role, and its open connections |
| `agent/language/` | What the person reads, one file for each language, and what some words mean in it |
| `agent/hearing/` | The ear, in Node: the microphone, who transcribes it (one class for each kind of provider) and the rule that says when an order ended |
| `agent/tests/` | Four folders, from the fastest to the slowest: `unit/`, `system/`, `models/` and `spoken/`. The last two ask the same in English and in Spanish. [Its README](agent/tests/README.md) says what each one needs |
| `hands/` | Go program that moves the mouse and types. `internal/host` has one file per system |
| `ui/` | The arrow, the panel and the window, in Blood. Each animation is one `look_*.blood`, and each shape of the window one `window_*.blood` |
| `brand/` | Logo, pointer, icon, fonts and the [rules to use them](brand/README.md) |

The style is the one of `ruff`, `prettier` and `gofmt`, and CI checks it.

### Another system, or another desktop

Each part only knows the ones to its right:

```
sayhop (product)  →  engine (one window)  →  platforms (system), providers (models)
```

So a feature written in `sayhop/` or in `engine/` works on every system without touching it: both only use the names in `agent/platforms/base.py`. A test fails if one part starts to know another that it should not.

1. A desktop of Linux is one file beside `niri.py`: a class that says which windows there are and moves them. The pictures, the reading of the programs, the sound and the programs come from what Linux already has. It needs a compositor that lets a program take pictures and move the mouse (wlr-screencopy and virtual pointer). GNOME and KDE do not have them: they need another way for both.
2. An operating system is a folder in `agent/platforms/`, a file in `hands/internal/host/`, and one in `scripts/`. Python does not start with a class that lacks one of the obligatory functions, and Go does not compile. `ui/` depends on what Blood can draw on that system.
3. `cd agent && python3 -m unittest tests.unit.test_contract` compares each desktop with the list of actions in `questions.py`. An action that is missing fails the test, unless the desktop says why in `lacks`. So a new action cannot stay on one system without anybody noticing.
4. `cd agent && python3 -m tests.system.platform` opens a small window, uses the mouse and the keyboard, and checks the effect.

### Another language

1. Copy `agent/language/es.py` with its two letters as the name, translate `TEXTS`, and say which words mean yes, stop, send or delete in it (`WORDS`). Add it to `LANGUAGES` in `agent/language/__init__.py`.
2. In `ui/words.blood`, add it to `Language` and write its words.
3. In `scripts/words.sh`, the messages of the command.
4. Copy `agent/tests/models/cases/en/`, translate the phrases and leave the `id` and the right answers. `python3 -m tests.models --language …` says how well it does.

`python3 -m unittest tests.unit.test_language tests.unit.test_cases` says what is missing. The questions to the models are in Spanish for every language: with the same phrases in English and in Spanish, the results are alike.

## Help, problems and changes

[CONTRIBUTING.md](CONTRIBUTING.md) says how to report what failed and how to change the code. For a problem of security, [SECURITY.md](SECURITY.md) has a private way.

## Licences

Sayhop is free under the [MIT licence](LICENSE).

`hands/` contains code from [fazai](https://github.com/nathabonfim59/fazai), MIT: see `hands/LICENSE.fazai`.
The fonts [Funnel Display](https://github.com/Dicotype/Funnel) and [Mona Sans](https://github.com/github/mona-sans) use the SIL Open Font License: see `brand/fonts/`. `SayhopSans.ttf` is one weight cut from Mona Sans, and `SayhopTitle.ttf` one from Funnel Display. The first one has another name because that licence reserves the name "Mona".
