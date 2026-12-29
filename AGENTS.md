# Sayhop, for agents

Sayhop listens to a person and uses their real desktop for them: macOS or Linux (Wayland), in English or in Spanish. This file is for you, the agent that somebody asked to set it up or to change it. `README.md` is for people.

## Set it up

You can do all of this alone, except what only a person can do. That is: type their password, paste a key, and allow three permissions on macOS. Do the steps in order. Each one ends with a check, and it is done when the check says so, not when it looks right.

**Say first what you will install, and wait for a yes.** After that, do not ask again for each step.

### 1. The computer

| | Run | It has to say |
|---|---|---|
| macOS | `sw_vers -productVersion; uname -m` | 15 or later, and `arm64` |
| Linux | `echo $XDG_SESSION_TYPE $XDG_CURRENT_DESKTOP` | `wayland`, with `niri`, `sway` or `Hyprland`. GNOME and KDE do not work: stop here and say it |

### 2. The tools

```bash
./sayhop build    # if something is missing, it lists all of it, each with the command that installs it. If not, it builds
```

On an empty Mac, that is:

```bash
xcode-select --install          # opens a window: the person clicks Install. Wait until `xcode-select -p` answers
brew install go node python     # without Homebrew, install it first from https://brew.sh: it asks for the password of the person
# and Blood, with the exact line that ./sayhop build prints. The version matters: it is the one of ui/package.lock
```

Done when `./sayhop build` ends without an error. The first time takes a few minutes.

### 3. The models

**Ask what they have**, if they did not say: which provider, and where the key is. To see what is there, list the *names* of the variables (`compgen -e | grep -i key`), never the values.

- **OpenRouter**: there is nothing to configure. The key goes in `~/.config/sayhop/openrouter.key` or in `OPENROUTER_API_KEY`. See Keys.
- **Another provider**: see [With other models](#with-other-models), and come back.

```bash
./sayhop models --json    # done when it says "ready": true
```

It asks each model something whose answer is known, with the real questions of the product, five times: all five have to be right. It takes 20 to 40 seconds, costs less than one US cent with the default models, and reads nothing of the person. To see the other language, put `SAYHOP_LANGUAGE=es` or `en` before it.

### 4. Install and start

```bash
./sayhop setup < /dev/null    # builds, installs the command and the entry in the menu of programs, and checks everything
./sayhop start
./sayhop status               # "It is on."
```

`setup` says if `sayhop` is not in the PATH. Until it is, use `./sayhop`.

On Linux, `./sayhop check` lists what the system still lacks, with the packages. One of them needs the person: `sudo usermod -aG input $USER`, and then they log in again.

### 5. The permissions of macOS

Sayhop asks for them the first time it starts: Accessibility, Screen Recording and Microphone. **You cannot give them, and you must not try.** Tell the person, in these words or yours:

> System Settings › Privacy & Security. Turn on Sayhop in Accessibility and in Screen & System Audio Recording, and allow the Microphone when it asks.

```bash
open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"    # takes them there
./sayhop stop; ./sayhop start; ./sayhop log 20    # after they allow them. The log names the ones that are missing
```

macOS gives the permissions to `~/Applications/Sayhop.app`. In your terminal, `./sayhop check` cannot know them: read the log. If the folder of this repository moves, run `setup` again, and macOS asks again.

If the person has more than one keyboard language, macOS may already use Ctrl + Space to change it. They can choose another talk key in the panel, or you can put it in `SAYHOP_KEY`.

### 6. Try it with the person

Only they can talk. Ask them to click the arrow at the top of the screen, and to say «open the calculator».

```bash
./sayhop log 20    # their words after [work], and [ok] at the end
```

If there are no words, look at the microphone. If the words are wrong, the ear heard something else: that is the model of `hear`. If the words are right and the order is not, see the line after them: it says what it did not find.

### 7. Tell them

Which model does each job, how long each one takes, what is slower or missing, and how to turn it off: `sayhop stop`. Sayhop does not start by itself with the computer.

## With other models

Nothing is tied to one provider.

1. **Read the documentation of that provider** for the address, the format, and the current names of its models. Do not write model names from memory. `./sayhop models --list` asks the provider for them with the key, and does not show it: write the file first with any name in `model`. With no documentation, that list is enough: guess the job of each one from its name, try `chat`, `responses` and `messages` in `api`, and let step 3 judge.
2. **Write `~/.config/sayhop/providers.json`**. See The file. To try another one without touching it, put its whole path in `SAYHOP_PROVIDERS`: that is only for trying, because the program menu does not know that variable.
3. **Run `./sayhop models --json`** and fix what it says until `ready` is true.

### Keys

- Never print a key, put it in a command, in this repository, or in the chat. Never ask for it in the chat.
- `providers.json` holds where the key is, not the key: `key_env` (name of a variable) or `key_file` (a file with only the key, mode 600).
- If the key is nowhere, give the person this line, and they paste it in their own terminal, where it is not shown:
  `(umask 077; read -rsp "Key: " k; printf %s "$k" > ~/.config/sayhop/provider.key)`
- `sayhop start` passes the variables named in `key_env`, but it does not see those of a shell that is not open. A `key_file` always works.

### The file

`default` is for every role. A role with its own block changes only what it says.

```json
{
  "default": {"url": "https://api.example.com/v1", "key_file": "~/.config/sayhop/provider.key", "api": "responses", "model": "a-fast-model"},
  "backup": {"model": "a-better-model"},
  "hear": {"model": "a-model-that-transcribes"}
}
```

| Field | What it is |
|---|---|
| `url` | Up to the version, without the route: `https://api.example.com/v1` |
| `api` | `chat` (`/chat/completions`, the default), `responses` (`/responses`), `messages` (`/messages`, of Anthropic) or `decisions` |
| `model` | Required, except with OpenRouter |
| `key_env`, `key_file` | Where the key is. Leave both out for a server that needs none |
| `headers` | More headers, for a gateway |
| `extra` | Goes in the body of every question: `{"service_tier": "priority"}` |
| `drop` | Names to leave out of the body, when the provider refuses one: `["temperature"]` |
| `web` | `true` if the model of `search` looks on the internet by itself. It usually needs a tool in `extra` too |

| Role | What it does | What to choose |
|---|---|---|
| `hear` | Turns the voice into text. It is another kind of service: it takes only `url` and the key from `default`, and always needs its own `model`. `api` is `transcriptions` (`/audio/transcriptions`) | One that transcribes, fast. If the provider has none, use another provider here, or a local Whisper server |
| `decide` | Which button, which program, may it send? Several times in each order | **The fastest that passes.** This is what the person feels |
| `extract` | Copies the text to write | The same as `decide` |
| `plan` | Writes the steps when `decide` is not sure | Fast, and starts to answer soon |
| `backup` | Joins when `plan` is slow | A better one, from another family if you can |
| `vision` | Reads small pictures | Small, with images |
| `look` | Says where each control is in a picture | With images, and good at places. Try another if it fails |
| `search` | Looks something up. Optional: without it, Sayhop opens the search in the browser | One with `web` |

### When `sayhop models` complains

| It says | Do this |
|---|---|
| `401`, `403` | The key, or where it is. Do not print it to check |
| `404` | Read the rest of the message. No such route: `url` has the route in it, or `api` is another one. No such model: take the name from `--list` |
| `2 of 5 times: …` | That model is right only sometimes. Use another in that role |
| `400 … temperature` (or another name) | Put that name in `drop`, in the block of that role |
| `would press … without permission` | **Do not go on with that model.** It would send or delete things that nobody asked for. Use another in `decide` |
| `its first line was …`, `it put … at …` | That model does not follow the format, or does not see well. Try another in that role |
| `skipped: true` | Only `search`: this provider has none, and Sayhop opens the search in the browser. It is fine |
| `slow: true` | It works, so it does not stop you, but the person will feel it. Try a smaller model, or less effort in `extra`. If there is no other, leave it and tell them |

More than this is slow, in seconds: `hear` 1.5, `decide` 1, `extract` 2, `plan` 2.5, `backup` 3, `vision` 2, `look` 5, `search` 12. `seconds` is the middle one of the five. Near the limit, `slow` can change from one run to the next: it is the same model. A chat model decides 2 to 8 times slower than the default one (README, Providers).

## Change the code

- **Layers**: `agent/sayhop/` (the product) uses `agent/engine/` (one window), and both use `agent/platforms/` (the system) and `agent/providers.py` (the models). Never the other way: `tests/unit/test_contract.py` checks it. `agent/language/` is below all of them.
- **One reason to change for each file.** Its first lines say what it does. If you need «and» to say it, make two.
- **A new format of provider** is one class in `agent/dialects.py`. **A new system** is one folder in `agent/platforms/`. **A new language** is one file in `agent/language/`, and its column in `ui/words.blood`. README, Layout, has the steps.
- **What a person says is understood by a model**, never by a rule for that phrase. If a phrase fails, make the question of `agent/sayhop/questions.py` clearer, and try it with phrases that you did not use to fix it, in both languages.
- **What the person reads** is written in English inside `say("…")`, and translated in `agent/language/es.py`. A test fails if one is missing. **What the models are asked** stays in Spanish: it was measured with phrases in both languages.
- Code, comments and commits are in English.

Write the test first, and see it fail. `agent/tests/README.md` is the map of the tests. From `agent/`:

```bash
python3 -m unittest discover -s tests/unit -t .                   # 20 s, no screen, no key. On macOS: ../.venv/bin/python
node --test --test-force-exit tests/unit/hearing/*.test.mjs       # the ear
ruff check . && ruff format --check .                             # the style. For .mjs, prettier; for hands/, gofmt
(cd ../hands && go vet ./... && go test ./...)
(cd ../ui && blood check . && blood test flow_tests.blood state_tests.blood look_glass_tests.blood)   # the screens
python3 -m tests.models --language en                             # the questions, with the real models. It costs cents
```

**Never run `tests.system` nor `tests.spoken` on the desktop that somebody is using**: they move the mouse and type. Use a session of its own.
