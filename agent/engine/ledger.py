"""What an order costs and what goes wrong meanwhile. Many threads write here."""

import threading


class Ledger:
    def __init__(self):
        self.usd = 0.0
        self.errors = []
        self._lock = threading.Lock()

    def paid(self, answer):
        """Adds what the provider says that this answer cost."""
        self.add((answer.get("usage") or {}).get("cost") or 0)

    def add(self, usd):
        with self._lock:
            self.usd += usd

    def failed(self, what, error):
        self.errors.append((what, str(error)[:120] or type(error).__name__))
