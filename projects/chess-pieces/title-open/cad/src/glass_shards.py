"""The glass ball, shattered: a 56 mm sphere cut into shards that fit back together exactly.

The cracks run the way glass breaks when it lands: radial planes fanning out from the
point of impact at the bottom of the ball, two shallow breaks across them, and one
oblique break. Every shard keeps its piece of the sphere's surface, so at the moment of
impact the shards still read as the whole ball.

Units are millimetres, the ball centred on the origin, the impact point at (0, 0, -28).

Run:     cad run src/glass_shards.py
Export:  cad model export <id> ../assets/models/glass_shards.glb --tolerance 0.02 --angle 3
"""

import math

import build123d as bd
from cad import model

RADIUS = 28.0
BIG = 240.0


def crack(origin, normal):
    """The two half-spaces either side of a crack plane, as big boxes."""
    plane = bd.Plane(origin=origin, z_dir=normal)
    above = plane * bd.Pos(0, 0, BIG / 2) * bd.Box(BIG, BIG, BIG)
    below = plane * bd.Pos(0, 0, -BIG / 2) * bd.Box(BIG, BIG, BIG)
    return above, below


def radial(azimuth, offset):
    """A vertical crack through the impact point, at this compass angle, nudged off centre."""
    a = math.radians(azimuth)
    normal = (math.cos(a), math.sin(a), 0.0)
    origin = (normal[0] * offset, normal[1] * offset, -RADIUS)
    return origin, normal


def tilted(height, lean, towards):
    """A shallow crack across the ball at this height, leaning this many degrees."""
    l = math.radians(lean)
    t = math.radians(towards)
    normal = (math.sin(l) * math.cos(t), math.sin(l) * math.sin(t), math.cos(l))
    return (0.0, 0.0, height), normal


CRACKS = [
    radial(8, 1.5),
    radial(49, -2.5),
    radial(97, 3.0),
    radial(141, -1.0),
    tilted(-13.0, 14, 30),
    tilted(7.0, -17, 200),
    ((7.0, -5.0, 12.0), (0.52, 0.31, 0.79)),
]


def shatter():
    shards = [bd.Sphere(RADIUS)]
    for origin, normal in CRACKS:
        sides = crack(origin, normal)
        broken = []
        for shard in shards:
            for side in sides:
                part = shard & side
                if part is None:
                    continue
                for solid in part.solids():
                    if solid.volume > 6.0:  # drop slivers the eye would never see
                        broken.append(solid)
        shards = broken
    return shards


@model
def glass_shards():
    children = []
    for index, shard in enumerate(shatter()):
        shard.label = f"shard_{index:02d}"
        shard.color = "#BFE6E0"
        children.append(shard)
    return bd.Compound(children=children, label="glass_shards")


if __name__ == "__main__":
    glass_shards()
