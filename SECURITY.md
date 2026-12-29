# Security

Sayhop reads the screen, moves the mouse and types for a person. A mistake here can send, pay or delete something, so reports are welcome.

## Report a problem

**Do not open a public issue.** Use [Report a vulnerability](https://github.com/lothesito/sayhop/security/advisories/new): only the maintainer sees it. Say what you did, what happened, your system, and the commit (`git rev-parse HEAD`).

Take your own text out of the log before you send it: `sayhop log` has your orders in it. Never send a key.

Only the last commit of `main` gets fixes.

## What matters most

- Something on the screen, in a page or in a file that makes Sayhop do what the person did not ask for.
- A button that sends, pays or deletes, pressed without permission.
- It reads or types a password field, a terminal or a password manager.
- A key that ends in the log, on the screen, in the arguments of a program, or in a server that it does not belong to.
- Something heard or sent with the microphone closed.

A model that understands a phrase wrong, with no harm, is a normal issue.

## What it does by design

With the microphone open, your voice, the text of the window in front and, sometimes, a picture of it go to the providers that you chose. [Privacy](README.md#privacy) says exactly what, and when. If that is not acceptable on a computer, do not use Sayhop there.
