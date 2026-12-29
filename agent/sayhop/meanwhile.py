"""What is said while an order is being done. The microphone hears the whole room, so each phrase is one of three things: another order, and then this one is left;
something more, that waits for this one to end; or talk, that is forgotten. Nothing else waits: an old order that is done late is worse than one that is not done."""

import threading

from engine.words import bare

CHANGE, THEN, TALK = "cambia", "sigue", "nada"


class Meanwhile:
    def __init__(self, judge, leave):
        """`judge(words, doing)` says which of the three it is. `leave(words)` stops what is being done, because of those words."""
        self.judge, self.leave = judge, leave
        self.turn = threading.Lock()
        self.doing = None  # [the words of the order that is being done]. A list: two orders with the same words are not the same one
        self.known = {}  # what was thought at a pause: the phrase often ends there
        self.waiting = []

    def begin(self, words, phrase=None):
        """`phrase` is the one with those words, if it had to wait."""
        with self.turn:
            self.doing, self.known = [words], {}
            if phrase in self.waiting:
                self.waiting.remove(phrase)

    def end(self):
        with self.turn:
            self.doing = None

    def forget(self):
        """The person wants everything to stop."""
        with self.turn:
            self._drop(self.waiting)

    def think(self, words):
        """The person made a pause: what they said until now is judged, in case it was all."""
        if doing := self.doing:
            self._judged(words, doing)

    def ended(self, phrase, words):
        """The whole phrase. It is judged in the background, and whoever wants to do it waits for that."""
        with self.turn:
            if not (doing := self.doing):
                return
            self.waiting.append(phrase)
            phrase.judge(lambda: self._decide(phrase, self._judged(words, doing).result(), words, doing))

    def _judged(self, words, doing):
        """The answer for these words, asked only once."""
        key = bare(words), id(doing)
        answer = self.known.get(key)
        if not answer:
            answer = self.known[key] = _Answer(lambda: self.judge(words, doing[0]))
        return answer

    def _decide(self, phrase, what, words, doing):
        with self.turn:
            if what == TALK:
                self._drop([phrase])
            elif what == CHANGE:
                self._drop(self.waiting[: self.waiting.index(phrase)] if phrase in self.waiting else [])
                if self.doing is doing:
                    self.leave(words)

    def _drop(self, phrases):
        for phrase in list(phrases):
            phrase.drop()
            self.waiting.remove(phrase)


class _Answer:
    """What a function returns, worked out in the background. Without an answer the phrase waits: an order is not lost for that."""

    def __init__(self, work):
        self.box = []
        self.job = threading.Thread(target=self._run, args=(work,), daemon=True)
        self.job.start()

    def _run(self, work):
        try:
            self.box.append(work())
        except Exception as x:
            print("meanwhile:", type(x).__name__, str(x)[:120], flush=True)

    def result(self):
        self.job.join()
        return self.box[0] if self.box else THEN
