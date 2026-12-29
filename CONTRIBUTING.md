# Contributing

Thank you. The most useful thing today is to try Sayhop on macOS, sway or Hyprland, and to say what failed.

## Something failed

Open an issue with your system, what you said, what you expected and what it did. `sayhop log 20` has the lines. **Read them before you paste them**: they have your orders, and names of your windows. For a problem of security, see [SECURITY.md](SECURITY.md).

## You want to change something

For a big change, open an issue first, so that you do not work for nothing. Then:

```bash
gh repo fork lothesito/sayhop --clone && cd sayhop    # or the Fork button, and git clone of your copy
./sayhop setup                                        # builds it. Without a key it ends by saying that the key is missing: enough to change the code
git switch -c one-subject                             # change it, and check it with the commands of AGENTS.md
git push -u origin one-subject && gh pr create        # the form asks what changes and how you checked it
```

**The checks of your pull request wait for the maintainer**, who reads the change before it runs. Until then GitHub says that a workflow awaits approval: nothing is broken. Then `style` and `mac` run for a few minutes, and an automatic reviewer may leave remarks: fix each one, or answer why not.

What a change needs:

1. [AGENTS.md](AGENTS.md#change-the-code) has the rules of the code and the commands to check it. They are the same for people and for agents.
2. Write the test first. [agent/tests/README.md](agent/tests/README.md) says where it goes.
3. If a phrase fails, change the question to the model, never add a rule for that phrase. Measure it in both languages, and put the numbers in the pull request.
4. One subject for each pull request. It can enter `main` when `style` and `mac` pass and every remark is resolved. The maintainer merges it.

The checks at GitHub use no models and no keys. If your change touches a question, run `python3 -m tests.models` with your own key.

What you contribute is under the [MIT licence](LICENSE) of the project.
