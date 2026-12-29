"""What the invented chat sent, read from its file and not from what the agent says. It works on any system."""

import json
import re


class Messages:
    def __init__(self, folder):
        self.folder = folder
        self.counted = {}  # messages of each file that belong to the orders before

    def sent(self, to, *words, file="sent"):
        """One message, and only one, since the order before this. Whole words: the ear wrote «mola» for «hola», and that is another message."""
        before = []

        def check(window):
            log = self.folder / file
            found = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            if not before:
                before.append(self.counted.get(file, 0))
            self.counted[file] = len(found)
            new = found[before[0] :]
            for m in new:
                print("     sent:", m["to"], "·", m["text"], flush=True)
            return len(new) == 1 and to in new[0]["to"] and all(re.search(rf"\b{word}\b", new[0]["text"].lower()) for word in words)

        return check
