"""Brush lettering: strokes with round ends and an outline, like the original logo."""
from math import cos, sin, radians, hypot


def arc(cx, cy, rx, ry, a, b, n=16):
    """Points along an ellipse from angle a to b (degrees, clockwise from right)."""
    return [(cx + rx * cos(radians(a + (b - a) * i / n)), cy + ry * sin(radians(a + (b - a) * i / n)))
            for i in range(n + 1)]


# Strokes on a unit box: x 0..1 is the letter's width, y 0..1 its height.
LETTERS = {
    'A': [[(0, 1), (.42, .08), (.5, 0), (.58, .08), (1, 1)], [(.16, .72), (.84, .72)]],
    'B': [[(0, 0), (0, 1)],
          [(0, 0), (.5, 0)] + arc(.5, .24, .42, .24, -90, 90) + [(0, .48)],
          [(0, .48), (.5, .48)] + arc(.5, .74, .5, .26, -90, 90) + [(0, 1)]],
    'C': [[(.92, .2)] + arc(.5, .5, .5, .5, -50, -310) + [(.92, .8)]],
    'D': [[(0, 0), (0, 1), (.35, 1)] + arc(.35, .5, .65, .5, 90, -90) + [(0, 0)]],
    'E': [[(.95, 0), (0, 0), (0, 1), (1, 1)], [(0, .5), (.75, .5)]],
    'F': [[(1, 0), (0, 0), (0, 1)], [(0, .5), (.8, .5)]],
    'H': [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, .5), (1, .5)]],
    'I': [[(0, 0), (0, 1)]],
    'L': [[(0, 0), (0, 1), (1, 1)]],
    'M': [[(0, 1), (.08, 0), (.5, .62), (.92, 0), (1, 1)]],
    'N': [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    'O': [arc(.5, .5, .5, .5, 0, 360, 24)],
    'R': [[(0, 0), (0, 1)],
          [(0, 0), (.5, 0)] + arc(.5, .27, .48, .27, -90, 90) + [(0, .54)],
          [(.45, .54), (1, 1)]],
    'S': [[(.92, .14)] + arc(.5, .25, .5, .25, -40, -270) + arc(.5, .75, .5, .25, -90, 140) + [(.05, .88)]],
    'T': [[(0, 0), (1, 0)], [(.5, 0), (.5, 1)]],
    'U': [[(0, 0), (0, .6)] + arc(.5, .6, .5, .4, 180, 0) + [(1, 0)]],
}


def distance(px, py, strokes):
    best = 1e9
    for pts in strokes:
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            t = max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / ((dx * dx + dy * dy) or 1)))
            best = min(best, hypot(px - ax - t * dx, py - ay - t * dy))
    return best


def place(letter, x, y, w, h, tilt=0):
    """Strokes of a letter scaled to a w by h box at (x, y), optionally leaning."""
    a = radians(tilt)
    out = []
    for pts in LETTERS[letter]:
        placed = []
        for u, v in pts:
            dx, dy = (u - .5) * w, (v - .5) * h
            placed.append((x + w / 2 + dx * cos(a) - dy * sin(a), y + h / 2 + dx * sin(a) + dy * cos(a)))
        out.append(placed)
    return out


def paint(buf, strokes, ink):
    """ink(distance, x, y) returns the new pixel, or None to leave it alone."""
    xs = [p[0] for pts in strokes for p in pts]
    ys = [p[1] for pts in strokes for p in pts]
    for y in range(max(0, int(min(ys)) - 8), min(len(buf), int(max(ys)) + 9)):
        for x in range(max(0, int(min(xs)) - 8), min(len(buf[0]), int(max(xs)) + 9)):
            v = ink(distance(x + .5, y + .5, strokes), x, y)
            if v is not None:
                buf[y][x] = v


def outlined(brush, edge, fill, outline):
    """Ink for a filled stroke with an outline around it."""
    return lambda d, x, y: fill(x, y) if d <= brush else outline if d <= brush + edge else None
