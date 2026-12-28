"""Where a window of niri is on the screen, without moving or resizing it.

niri tells the position of floating windows only. For the others it tells sizes and order, and that is nearly enough: a column can only rest
against one side of the free area, or in the middle, so there are a few candidate positions. When more than one is left, the picture decides:
the real one has a border on both sides."""

from PIL import ImageChops


def candidates(win, windows, area, gap):
    """The views of the workspace where this window's column can be: each one gives the left edge of every column, by number."""
    c = win["layout"]["pos_in_scrolling_layout"][0]
    W = {}
    for w in windows:
        if w["workspace_id"] == win["workspace_id"] and (p := w["layout"]["pos_in_scrolling_layout"]):
            W[p[0]] = max(W.get(p[0], 0), w["layout"]["tile_size"][0])
    x0, x1, me = area[0], area[0] + area[2], W[c]
    at, x = {}, 0
    for k in sorted(W):
        at[k] = x
        x += W[k] + gap
    views = [x0 + gap - at[k] for k in at if k <= c] + [x1 - gap - W[k] - at[k] for k in at if k >= c] + [x0 + (area[2] - me) / 2 - at[c]]
    out = []
    for v in views:
        x = v + at[c]
        if (x0 - 2 <= x and x + me <= x1 + 2 or me > area[2] - 2 * gap) and all(abs(v - o) > 2 for o, _ in out):
            out.append((v, {k: (v + at[k], W[k]) for k in at}))
    return c, [V for _, V in out] or [{k: (x0 + gap - at[c] + at[k], W[k]) for k in at}]


def pick(im, k, views, area, gap):
    """The view whose window borders are where the picture has them, and nowhere else. None when two of them look alike."""
    y, h = area[1] + gap, area[3] - 2 * gap
    top, end = area[0] + 3, area[0] + area[2] - 3
    cut = {}

    def edge(x):
        x = round(x)
        if x not in cut:
            z = [im.crop((v, round((y + 14) * k), v + 1, round((y + h - 14) * k))) for v in (round((x - 2) * k), round((x + 2) * k))]
            d = ImageChops.difference(*z).convert("L").histogram()
            cut[x] = sum(d[7:]) / max(1, sum(d))
        return cut[x]

    E = [{x for q, w in V.values() for x in (q, q + w) if top < x < end} for V in views]
    every = []
    for x in sorted(set().union(*E)):
        if not every or x - every[-1] > 3:
            every.append(x)
    P = sorted(
        (
            (sum(edge(x) if any(abs(x - e) <= 3 for e in S) else 1 - edge(x) for x in every) / max(1, len(every)), i)
            for i, S in enumerate(E)
        ),
        reverse=True,
    )
    return views[P[0][1]] if P[0][0] >= 0.6 and P[0][0] - P[1][0] >= 0.1 else None


def origin(win, windows, area, out, center, shot):
    """Top left corner of the window in the coordinates of the output. `center` moves the column to the middle: only for when nothing else decides."""
    l = win["layout"]
    ow, oh = l["window_offset_in_tile"]
    w, h = l["window_size"]
    if p := l["tile_pos_in_workspace_view"]:
        return p[0] + ow, p[1] + oh
    if [w, h] == [out.width, out.height] or not l["pos_in_scrolling_layout"]:
        return 0, 0
    if abs(w - area[2]) < 2 and abs(h - area[3]) < 2:
        return area[0], area[1]
    C = {}
    for v in windows:
        if v["workspace_id"] == win["workspace_id"] and (p := v["layout"]["pos_in_scrolling_layout"]):
            C.setdefault(p[0], {})[p[1]] = v["layout"]["tile_size"][1]
    c, i = l["pos_in_scrolling_layout"]
    rows = C[c]
    gap = min((max(0, (area[3] - sum(r.values())) / (len(r) + 1)) for r in C.values() if sum(r.values()) < area[3]), default=0)
    y = (
        area[1] + gap + (sum(v + gap for k, v in rows.items() if k < i) if sum(rows.values()) < area[3] else 0)
    )  # taller than the screen: they are tabs, one over the other
    tw = l["tile_size"][0]
    c, views = candidates(win, windows, area, gap)
    V = views[0]
    if len(views) > 1:
        im = shot((out.x, out.y, out.width, out.height))
        V = pick(im, im.width / out.width, views, area, gap)
        if not V:
            center()
            V = {c: (area[0] + (area[2] - tw) / 2, tw)}
    return V[c][0] + ow, y + oh
