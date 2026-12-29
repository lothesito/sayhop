"""Provider layer. Each role (hear, decide, extract, plan, backup, vision, look, search, speech) can use a different provider.

A block has: url, model, key_env or key_file, and api, the format that it takes: chat, responses, messages (Anthropic) or decisions;
for hear, transcriptions or scribe. Also headers, extra (goes in every question) and drop (names to leave out of it).
Without configuration every role uses OpenRouter. To change it, copy providers.example.json to ~/.config/sayhop/providers.json
(or point SAYHOP_PROVIDERS to another file). Keys come from the environment or from a key file; they are never printed.

    python3 providers.py    says which provider each role uses and which key is missing"""

import copy
import functools
import http.client
import json
import os
import queue
import ssl
import time
from urllib.parse import urlsplit

import dialects
from dialects import Refused

ESSENTIAL = ("hear", "decide", "extract", "plan", "backup", "vision")
NEEDED = (*ESSENTIAL, "look", "search")
ROLES = (*NEEDED, "speech")  # the last one only makes the voices of the tests
CONFIG = os.path.expanduser("~/.config/sayhop/")
OPENROUTER = dict(
    url="https://openrouter.ai/api/v1", key_env="OPENROUTER_API_KEY", key_file=CONFIG + "openrouter.key", openrouter=True
)  # only the default: see AGENTS.md for any other
IDLE = 20  # seconds that an unused connection is trusted
BROKEN = (OSError, http.client.HTTPException)


# --- what the person chose


@functools.cache
def _file():
    path = os.environ.get("SAYHOP_PROVIDERS") or CONFIG + "providers.json"
    if not os.path.exists(path):
        if os.environ.get("SAYHOP_PROVIDERS"):
            raise RuntimeError(f"SAYHOP_PROVIDERS: there is no file {path}. Give its whole path")
        return {}
    with open(path) as f:
        chosen = json.load(f)
    if unknown := set(chosen) - set(ROLES) - {"default"}:
        raise RuntimeError(f"{path}: unknown roles {sorted(unknown)}; use default or {', '.join(ROLES)}")
    return chosen


def config(role):
    """Settings of a role: its own block over «default» over OpenRouter. A block with another url inherits no OpenRouter key."""
    c = dict(OPENROUTER)
    general = _file().get("default")
    if role == "hear" and general:  # another kind of service: only the address and the key are for it too
        general = {name: v for name, v in general.items() if name in ("url", "key_env", "key_file", "openrouter")}
    for block in (general, _file().get(role)):
        if block:
            c = {**(c if block.get("url", c["url"]) == c["url"] else {}), **block}
    c["url"] = c["url"].rstrip("/")
    ours = c.get("openrouter", False)
    if role == "hear":
        c.setdefault("api", "scribe" if ours else "transcriptions")
    else:
        c.setdefault("api", "decisions" if ours else "chat")
        if c["api"] not in dialects.KINDS:
            raise RuntimeError(f"role {role}: api has to be one of {', '.join(sorted(dialects.KINDS))}")
    if not ours and not c.get("model"):
        raise RuntimeError(f"role {role}: set a model {'that transcribes ' if role == 'hear' else ''}for {c['url']}")
    return c


def key(role):
    c = config(role)
    path = os.path.expanduser(c.get("key_file") or "")
    found = os.environ.get(c.get("key_env") or "", "").strip()
    if not found and path and os.path.exists(path):
        with open(path) as f:
            found = f.read().strip()
    if not found and (c.get("key_env") or c.get("key_file")):
        raise RuntimeError(f"role {role}: no key. Set {c.get('key_env')} or write it to {path or 'key_file'}")
    return found


def check_keys(roles=NEEDED):
    """Raises when one is missing."""
    for role in roles:
        key(role)


def hearing(language):
    """Settings for hearing/ear.mjs. `language`: two letters, unless the file of the person says another."""
    c = config("hear")
    return dict(
        url=c["url"],
        api=c["api"],
        modelo=c.get("model") or "elevenlabs/scribe-v3-live",
        idioma=c.get("language") or language,
        llave=key("hear"),
    )


# --- connections


class Connection:
    """A kept-alive connection to the provider of one role."""

    def __init__(self, role):
        self.role, self.config = role, config(role)
        self.kind = dialects.KINDS.get(self.config["api"], dialects.KINDS["chat"])
        url = urlsplit(self.config["url"])
        self.base = url.path
        if url.scheme == "https":
            self.http = http.client.HTTPSConnection(url.netloc, timeout=30, context=ssl.create_default_context())
        else:
            self.http = http.client.HTTPConnection(url.netloc, timeout=30)

    def warm(self):
        """Opens it ahead of time, to save that wait later. Without a network it is opened by its first request."""
        try:
            self.http.connect()
        except OSError:
            pass

    def send(self, path, body):
        """Returns the answer of the provider, still to be read."""
        body = {name: v for name, v in {**body, **self.config.get("extra", {})}.items() if name not in self.config.get("drop", ())}
        return self._request("POST", path, json.dumps(body))

    def names(self):
        """The models that this provider lists."""
        return sorted(m["id"] for m in json.loads(self._request("GET", "/models", None).read())["data"])

    def _request(self, method, path, body):
        secret = key(self.role)
        headers = {"Content-Type": "application/json", **self.kind.headers(secret), **self.config.get("headers", {})}
        self.http.request(method, self.base + path, body, headers)
        answer = self.http.getresponse()
        if answer.status != 200:
            says = answer.read().decode(errors="replace")
            raise Refused(
                f"{answer.status} {(says.replace(secret, '…') if secret else says)[:240]}"
            )  # some repeat the key, and this goes to the log
        return answer

    def fit(self, body):
        """The same question with the model of this provider, and without what it does not understand."""
        body = copy.deepcopy(body)
        if self.config.get("model"):
            body["model"] = self.config["model"]
        if dialects.FIXED.search(body.get("model") or ""):
            body.pop("temperature", None)
        return body if self.config.get("openrouter") else dialects.plain(body)

    def chat(self, body):
        """A question in the format of this provider. The answer is still to be read, and in its format."""
        return self.send(self.kind.path, self.kind.out(self.fit(body)))


class Lines:
    """Open connections of one role, ready for the next question: opening one takes longer than many answers."""

    def __init__(self, role):
        self.role = role
        self.free = queue.LifoQueue()

    def open(self, n):
        """Has n of them ready."""
        ready = sum(time.time() - used < IDLE / 2 for _, used in list(self.free.queue))
        for _ in range(n - ready):
            c = Connection(self.role)
            c.warm()
            self._keep(c)

    def ask(self, path, body):
        """The whole answer, as JSON."""
        return self._use(lambda c: _ask(c, path, body))

    def read(self, path, body):
        """The answer as raw bytes."""
        return self._use(lambda c: c.send(path, c.fit(body)).read())

    def stream(self, body):
        """The answer line by line, while it is being written."""
        c, answer = self._try(lambda c: c.chat(body))
        yield from map(c.kind.event, answer)
        self._keep(c)

    def _use(self, what):
        c, answer = self._try(what)
        self._keep(c)
        return answer

    def _try(self, what):
        if c := self._ready():
            try:
                return c, what(c)
            except BROKEN:
                pass  # the provider closed it meanwhile
        c = Connection(self.role)
        return c, what(c)

    def _ready(self):
        while True:
            try:
                c, used = self.free.get_nowait()
            except queue.Empty:
                return None
            if time.time() - used < IDLE:
                return c

    def _keep(self, c):
        self.free.put((c, time.time()))


def _ask(c, path, body):
    if path == dialects.CHAT:
        return c.kind.back(json.loads(c.chat(body).read()))
    if path == dialects.DECISIONS and c.config["api"] != "decisions":
        return dialects.decided(body, c.kind.back(json.loads(c.chat(dialects.decision(body)).read())))
    return json.loads(c.send(path, c.fit(body)).read())


def names(role):
    """The models that the provider of a role lists."""
    return Connection(role).names()


@functools.cache
def lines(role):
    return Lines(role)


def main():
    for role in ROLES:
        c = config(role)
        try:
            state = "ok" if key(role) else "none needed"
        except RuntimeError:
            state = f"MISSING ({c.get('key_env')})"
        print(f"{role:<8} {c['api']:<15} {c['url']:<42} model {c.get('model') or 'built-in':<34} key {state}")


if __name__ == "__main__":
    main()
