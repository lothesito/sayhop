# Contributing

Thank you. The most useful thing today is to try Sayhop on macOS, sway or Hyprland, and to say what failed.

## Something failed

Open an issue with your system, what you said, what you expected and what it did. `sayhop log 20` has the lines. **Read them before you paste them**: they have your orders, and names of your windows. For a problem of security, see [SECURITY.md](SECURITY.md).

## You want to change something

1. [AGENTS.md](AGENTS.md#change-the-code) has the rules of the code and the commands to check it. They are the same for people and for agents.
2. Write the test first. [agent/tests/README.md](agent/tests/README.md) says where it goes.
3. If a phrase fails, change the question to the model, never add a rule for that phrase. Measure it in both languages, and put the numbers in the pull request.
4. One subject for each pull request. It enters `main` when `style` and `mac` pass.

The checks at GitHub use no models and no keys. If your change touches a question, run `python3 -m tests.models` with your own key.

What you contribute is under the [MIT licence](LICENSE) of the project.
