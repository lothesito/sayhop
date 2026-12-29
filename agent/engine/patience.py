"""Waiting for a model only while somebody wants the answer."""

import queue
import threading

LOOK = 0.03  # seconds between two looks


class Stopped(Exception):
    "The person does not want this any more."


def unless(stopped, work):
    """What `work()` returns, or Stopped as soon as `stopped()` says so. Then the work ends alone and nobody reads it: never use it for something that touches the screen."""
    box = queue.Queue()

    def run():
        try:
            box.put((work(), None))
        except Exception as x:
            box.put((None, x))

    threading.Thread(target=run, daemon=True).start()
    result, failed = take(box, stopped)
    if failed:
        raise failed
    return result


def take(box, stopped, most=None):
    """The next thing in a queue. Raises Stopped, or queue.Empty after `most` seconds."""
    left = most
    while not stopped():
        try:
            return box.get(timeout=LOOK)
        except queue.Empty:
            if left is not None and (left := left - LOOK) <= 0:
                raise
    raise Stopped
