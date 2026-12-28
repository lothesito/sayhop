"""Where a menu is when its program leaves it out of the tree of the window. The program knows its size and its rows, but on Wayland not its place."""

TEXT = 6, 64  # points from the left: where every row has its icon or the start of its text
SHADOW = 14  # points around it. Farther to the left there is nothing of the menu


def corner(size, rows, at, window, room, changed, left=None):
    """A menu opens with its corner at the pointer. If it does not fit, the desktop turns it to the other side or moves it, and only the picture tells.

    `rows` are the (top, height) of the entries, `room` is how far the monitor goes, and `changed(x, y, w, h)` says whether the picture is different
    there. A submenu opens beside an entry: `at` is its right side and `left` the other one."""
    (w, h), (x, y) = size, at
    turned = (x if left is None else left) - w
    across = [x] if x + w <= window[0] else [*([x] if x + w <= room[0] else []), turned, window[0] - w, room[0] - w]
    down = [y] if y + h <= room[1] else [y - h, room[1] - h]
    places = [(a, b) for a in across for b in down]
    if len(places) == 1:
        return places[0]

    def seen(place, begin, end):
        return sum(changed(place[0] + begin, place[1] + top + height / 4, end - begin, height / 2) for top, height in rows)

    return max(places, key=lambda place: seen(place, *TEXT) - seen(place, -w, -SHADOW))
