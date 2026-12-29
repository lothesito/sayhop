# Sayhop, for agents

Sayhop listens to a person and uses their real desktop for them: Linux (Wayland) or macOS. This file is for you, the agent that somebody asked to set it up or to change it. `README.md` is for people.

## Set it up with the models that the person has

Nothing is tied to one provider. The file is right when `./sayhop models` answers `ready: true`, not when it looks right. Then comes the installation.

1. **Ask what they have**, if they did not say: which provider, and where the key is. To see what is there, list the *names* of the variables (`compgen -e | grep -i key`), never the values. If they have OpenRouter, there is nothing to configure: go to step 5.
2. **Read the documentation of that provider** for the address, the format, and the current names of its models. Do not write model names from memory. `./sayhop models --list` asks the provider for them with the key, and does not show it: write the file first with any name in `model`. With no documentation, that list is enough: guess the job of each one from its name, try `chat`, `responses` and `messages` in `api`, and let step 4 judge.
3. **Write `~/.config/sayhop/providers.json`**. See below. To try another one without touching it, put its whole path in `SAYHOP_PROVIDERS`: that is only for trying, because the program menu does not know that variable.
4. **Run `./sayhop models --json`** and fix what it says until `ready` is true. It asks each model something whose answer is known, with the real questions of the product, five times: all five have to be right. It takes 20 to 40 seconds, costs less than one US cent with the default models, and reads nothing of the person.
5. **Install**: `./sayhop check` lists what the system lacks and how to get it. Ask before you install system packages. Then `./sayhop setup < /dev/null`, and `./sayhop start`. On macOS, the person has to allow three permissions: you cannot do that.
6. **Tell them** which model does each job, how long it takes, and what is slower or missing.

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

- **Layers**: `agent/sayhop/` (the product) uses `agent/engine/` (one window), and both use `agent/platforms/` (the system) and `agent/providers.py` (the models). Never the other way: `tests/test_contract.py` checks it.
- **A new format of provider** is one class in `agent/dialects.py`. A new system is one folder in `agent/platforms/`.
- **What a person says is understood by a model**, never by a rule for that phrase. If a phrase fails, make the question of `agent/sayhop/questions.py` clearer, and try it with phrases that you did not use to fix it.
- Write the test first, and see it fail. From `agent/`:

```bash
python3 -m unittest tests.test_logic tests.test_engine tests.test_contract tests.test_dialects tests.test_trial tests.test_atspi tests.test_meanwhile
node --test tests/ending.test.mjs tests/room.test.mjs tests/ear.test.mjs
ruff check . && ruff format --check .
```

- `tests/desktop.py` talks to the real program and moves the mouse. Run it only in a separate session, never on the desktop that somebody is using.
- Code, comments and commits are in English. What the person reads or hears, and what the models are asked, is in Spanish.
