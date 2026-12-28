"""What is worked out while the person still talks, in the background: reading the window, and what the latest words mean. The ear and the piece never wait for it."""

import threading


class Ahead:
    def __init__(self, read, think):
        """`read()` reads the window and `think(words)` gets ready for these words. One runs after the other, never both."""
        self.read, self.think = read, think
        self.news = threading.Condition()
        self.job = self.words = self.thought = None
        self.seen = False
        self.over = True

    def start(self):
        """A new order. Nothing is read until there is a reason: with the microphone open, most sounds are not an order."""
        self.stop()
        with self.news:
            self.words = self.thought = None
            self.seen = self.over = False

    def go(self, words=None):
        """Reads the window, once. The words may still change: only the latest ones are worked out."""
        with self.news:
            if self.over:
                return
            if words:
                self.words = words
                self.news.notify_all()
            if not self.job:
                self.job = threading.Thread(target=self._work, daemon=True)
                self.job.start()

    def _work(self):
        try:
            self.read()
            while True:
                with self.news:
                    self.seen = True
                    self.news.notify_all()
                    self.news.wait_for(lambda: self.over or self.words != self.thought)
                    if self.over:
                        return
                    words = self.words
                self.think(words)
                with self.news:
                    self.thought = words
        finally:
            self.cancel()

    def ready(self, most=None):
        """Waits until the window is read and the latest words are worked out, at most these seconds."""
        with self.news:
            return self.news.wait_for(lambda: self.over or self.seen and self.words == self.thought, most) and not self.over

    def cancel(self):
        """Whoever waits goes on at once. What is running ends by itself."""
        with self.news:
            self.over = True
            self.news.notify_all()

    def stop(self):
        """From here on nothing runs in the background."""
        self.cancel()
        if self.job:
            self.job.join()
            self.job = None

    @property
    def working(self):
        return bool(self.job and self.job.is_alive())
