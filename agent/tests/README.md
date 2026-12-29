# Tests

From the fastest to the slowest. Each folder needs one more thing than the one above it. Run everything from `agent/`.

| Folder | What it proves | Needs | Run |
|---|---|---|---|
| `unit/` | The logic of each part, with models and a screen that are invented. It has the same folders as the code | Nothing. 20 s | `python3 -m unittest discover -s tests/unit -t .`<br>`node --test --test-force-exit tests/unit/hearing/*.test.mjs` |
| `system/` | The operating system does what `platforms/base.py` promises: mouse, keyboard, windows, pictures. And the whole program starts and stops | A screen that nobody is using | `python3 -m tests.system.platform`<br>`python3 -m tests.system.start` |
| `models/` | The questions get the right answer from the real models | A key. It costs cents | `python3 -m tests.models --language en` |
| `spoken/` | A voice gives an order, and the effect is seen from outside: a file, a window, a message | niri, the programs of `spoken/cases.py`, and a key | `python3 -m tests.spoken --language en` |

`sayhop models` is another thing: it is for the person who installs Sayhop, and it says if their provider is good enough.

## In both languages

The same questions are asked in English and in Spanish, with the same right answers.

- `models/cases/en/` and `models/cases/es/` have the same files, with the same `id` in each case. `world.json` is an invented computer: its programs, its windows and its tabs. The right answers use names that are the same in both. The orders for a window are asked twice, with the screen in each language: many people have their programs in another one.
- `spoken/cases.py` is written in English, and `spoken/phrases.py` has the Spanish. The programs and Sayhop start with that language in the system, and nothing tells Sayhop which one it is. A case ends in `GOOD`, `BAD` or `LOOK`. `LOOK` is an open menu or a sum in a picture, which only a person can judge: `PICS=folder` leaves a picture after each order.
- `sounds/` has the voices, one file for each phrase and language. After a new phrase, `python3 -m tests.voices` makes the ones that are missing.

`unit/test_cases.py` fails if a case is in one language and not in the other, or if its right answer changes.

## A new case

1. Something failed for a person: write a phrase that fails for the same reason, not the same phrase.
2. Put it in the file of its group in `models/cases/`, in both languages, and see it fail.
3. Fix the question, not the phrase. Then try it with others that you did not look at.
4. Run the whole group with `--rounds 3`: a better question for one phrase can be a worse one for the rest.
