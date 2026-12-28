"""Which model does each job, and how it is asked. A block of providers.json wins over these names."""

import base64
import io
import re

JEV = "typesafe/jev-1.16"
EXTRACT = "liquid/d1.2"
PLANNER = "deepseek/deepseek-v4.1-flash-1214"
BACKUP = "anthropic/claude-haiku-5.5"
NAMES = "google/gemini-2.5-flash-lite"  # says what a small picture is
LOOK = "google/gemini-3.1-flash-lite"  # finds the controls in a big one

CHAT = "/chat/completions"
DECISIONS = "/decisions"
FASTEST = dict(sort="latency")


def writing(model, messages, stream=True):
    """The body of a question that is answered with text, after thinking a little."""
    body = dict(
        model=model,
        messages=messages,
        stream=stream,
        max_tokens=3000,
        usage=dict(include=True),
        reasoning=dict(effort="low"),
        provider=FASTEST,
    )
    if not re.search("claude|gpt-[56]", model):
        body["temperature"] = 0
    return body


def at_once(model, messages):
    """The body of a question with a short answer that needs no thinking."""
    return {**writing(model, messages, stream=False), "max_tokens": 200, "reasoning": dict(enabled=False)}


def looking(model, ask, image, kind="PNG", **settings):
    """The body of a question about a picture."""
    f = io.BytesIO()
    image.save(f, kind, **(dict(quality=88) if kind == "JPEG" else {}))
    url = f"data:image/{kind.lower()};base64," + base64.b64encode(f.getvalue()).decode()
    content = [dict(type="text", text=ask), dict(type="image_url", image_url=dict(url=url))]
    return dict(model=model, temperature=0, usage=dict(include=True), messages=[dict(role="user", content=content)], **settings)


def text_of(answer):
    return answer["choices"][0]["message"].get("content") or ""
