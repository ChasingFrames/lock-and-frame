"""Compare two stills pixel for pixel.

    python frame_diff.py a.png b.png            # determinism: the same time taken twice, want 0
    python frame_diff.py a.png b.png c.png d.png  # loop seam: is a->b (across the seam) no bigger
                                                  # than c->d (an ordinary one-frame step)?

Needs Pillow and numpy.
"""
import sys

import numpy as np
from PIL import Image


def load(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(int)


def measure(a, b):
    d = np.abs(load(a) - load(b)).max(axis=2)
    ys, xs = np.nonzero(d)
    box = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None
    return {"differing": int((d > 0).sum()), "over8": int((d > 8).sum()), "max": int(d.max()), "mean": round(float(d.mean()), 3), "box": box}


def main():
    args = sys.argv[1:]
    if len(args) not in (2, 4):
        sys.exit(__doc__)
    first = measure(args[0], args[1])
    print("a vs b:", first)
    if len(args) == 2:
        print("identical" if first["differing"] == 0 else "DIFFERENT: something in the frame is not a function of time alone")
        return
    second = measure(args[2], args[3])
    print("c vs d:", second)
    ratio = first["mean"] / second["mean"] if second["mean"] else float("inf")
    print("seam step is %.2fx an ordinary step" % ratio, "(fine)" if ratio < 1.5 else "(a visible jump is likely)")


if __name__ == "__main__":
    main()
