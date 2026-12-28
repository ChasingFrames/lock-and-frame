"""A Staunton-style chess set for the title sequence, one model per piece and one for the row.

Units are millimetres, +Z up, each piece standing on z=0 with its axis on the origin.
The pieces are lathe profiles (line and spline sections revolved about Z) with the
details cut or fused on: the rook's crenels, the bishop's mitre slot, the queen's
scalloped coronet, the king's cross, and a knight whose head is an extruded silhouette
tapered towards the muzzle.

Run:     cad run src/chess_set.py
Export:  cad model export <chess_set id> ../assets/models/chess_set.glb --tolerance 0.05 --angle 5
"""

import math

import build123d as bd
from cad import model

IVORY = "#F2F1EE"


# ---- lathe helpers -------------------------------------------------------------

def _p(r, z):
    return (r, 0.0, z)


def lathe(sections):
    """Revolve a profile about Z.

    sections is a list of ("L", [(r, z), ...]) polylines and ("S", [(r, z), ...])
    splines, each starting where the one before it ended, the first starting on the
    axis and the last ending on it.
    """
    edges = []
    for kind, pts in sections:
        pts3 = [_p(r, z) for r, z in pts]
        if kind == "L":
            edges.extend(bd.Polyline(*pts3).edges())
        else:
            edges.append(bd.Spline(*pts3))
    first = sections[0][1][0]
    last = sections[-1][1][-1]
    edges.append(bd.Line(_p(*last), _p(*first)))
    face = bd.Face(bd.Wire(edges))
    return bd.revolve(face, bd.Axis.Z)


def foot(radius):
    """The shared foot: a flat, a bullnose and a step, ending at (radius - 2.9, 7.5)."""
    return [
        ("L", [(0, 0), (radius, 0), (radius, 2.5)]),
        ("S", [(radius, 2.5), (radius - 0.3, 4.5), (radius - 1.7, 6.0)]),
        ("L", [(radius - 1.7, 6.0), (radius - 2.9, 6.0), (radius - 2.9, 7.5)]),
    ]


def finish(shape, label):
    shape.label = label
    shape.color = IVORY
    return shape


# ---- pieces --------------------------------------------------------------------

def pawn_body():
    r = 13.5
    body = lathe(
        foot(r)
        + [
            ("S", [(r - 2.9, 7.5), (8.0, 10.0), (5.2, 16.0), (4.2, 22.0), (4.6, 26.0)]),
            ("L", [(4.6, 26.0), (8.2, 27.0), (8.2, 28.6), (5.0, 29.8), (0, 29.8)]),
        ]
    )
    head = bd.Pos(0, 0, 37.2) * bd.Sphere(8.4)
    return finish(body + head, "pawn")


def rook_body():
    r = 15.0
    body = lathe(
        foot(r)
        + [
            ("S", [(r - 2.9, 7.5), (10.4, 10.0), (9.4, 16.0), (9.0, 25.0), (9.4, 33.0)]),
            ("L", [(9.4, 33.0), (12.2, 34.4), (12.2, 36.6), (10.8, 37.6), (12.8, 39.4),
                   (12.8, 50.0), (0, 50.0)]),
        ]
    )
    cup = bd.Pos(0, 0, 47.5) * bd.Cylinder(9.4, 6.0)
    body = body - cup
    slots = [
        bd.Rot(0, 0, 60 * i) * (bd.Pos(11.0, 0, 48.5) * bd.Box(8.0, 4.4, 6.0))
        for i in range(6)
    ]
    body = body - slots
    return finish(body, "rook")


def bishop_body():
    r = 15.5
    body = lathe(
        foot(r)
        + [
            ("S", [(r - 2.9, 7.5), (8.2, 11.0), (5.0, 20.0), (4.0, 33.0), (4.6, 42.0)]),
            ("L", [(4.6, 42.0), (9.2, 43.2), (9.2, 45.0), (6.0, 46.2), (7.4, 47.2),
                   (7.4, 48.6), (5.2, 49.4)]),
            ("S", [(5.2, 49.4), (8.2, 53.5), (8.4, 58.0), (5.6, 64.0), (2.2, 68.0)]),
            ("L", [(2.2, 68.0), (0, 68.0)]),
        ]
    )
    finial = bd.Pos(0, 0, 69.8) * bd.Sphere(2.7)
    body = body + finial
    # The mitre: a thin slot cut down into the head at an angle.
    slot = bd.Pos(4.6, 0, 62.0) * bd.Rot(0, -38, 0) * bd.Box(1.7, 24.0, 15.0)
    body = body - slot
    return finish(body, "bishop")


def queen_body():
    r = 17.0
    body = lathe(
        foot(r)
        + [
            ("S", [(r - 2.9, 7.5), (9.0, 11.5), (5.6, 24.0), (4.6, 42.0), (5.2, 54.0)]),
            ("L", [(5.2, 54.0), (10.2, 55.4), (10.2, 57.4), (6.6, 58.6), (8.2, 59.8),
                   (8.2, 61.2), (5.8, 62.0)]),
            ("S", [(5.8, 62.0), (6.6, 66.0), (8.6, 71.0), (11.0, 75.6)]),
            ("L", [(11.0, 75.6), (11.0, 77.4), (0, 77.4)]),
        ]
    )
    dome = bd.Pos(0, 0, 75.0) * bd.Sphere(8.6)
    finial = bd.Pos(0, 0, 85.4) * bd.Sphere(2.7)
    body = body + dome + finial
    # The coronet: eight scallops bitten out of the rim.
    bites = [
        bd.Rot(0, 0, 45 * i) * (bd.Pos(11.4, 0, 78.4) * bd.Sphere(2.9))
        for i in range(8)
    ]
    body = body - bites
    return finish(body, "queen")


def king_body():
    r = 18.5
    body = lathe(
        foot(r)
        + [
            ("S", [(r - 2.9, 7.5), (9.8, 12.0), (6.0, 26.0), (5.0, 46.0), (5.6, 60.0)]),
            ("L", [(5.6, 60.0), (11.0, 61.4), (11.0, 63.6), (7.0, 64.8), (8.8, 66.0),
                   (8.8, 67.6), (6.2, 68.4)]),
            ("S", [(6.2, 68.4), (7.2, 73.0), (9.4, 78.5), (11.6, 82.6)]),
            ("L", [(11.6, 82.6), (11.6, 84.6), (0, 84.6)]),
        ]
    )
    dome = bd.Pos(0, 0, 81.6) * bd.Sphere(9.2)
    post = bd.Pos(0, 0, 95.5) * bd.Box(3.6, 3.0, 12.0)
    bar = bd.Pos(0, 0, 96.5) * bd.Box(10.4, 3.0, 3.6)
    body = body + dome + post + bar
    return finish(body, "king")


def knight_body():
    r = 15.5
    base = lathe(
        foot(r)
        + [
            ("S", [(r - 2.9, 7.5), (11.8, 9.0), (11.4, 11.0), (11.8, 12.6)]),
            ("L", [(11.8, 12.6), (0, 12.6)]),
        ]
    )

    # Side silhouette of the head in the XZ plane, facing +X.
    def q(x, z):
        return (x, 0.0, z)

    edges = [
        bd.Spline(q(-8.6, 11.6), q(-9.6, 22.0), q(-8.4, 34.0), q(-5.2, 45.0), q(-1.2, 53.0), q(1.4, 58.2)),
        *bd.Polyline(q(1.4, 58.2), q(3.0, 62.0), q(4.6, 57.0)).edges(),
        bd.Spline(q(4.6, 57.0), q(8.0, 54.0), q(11.8, 48.4), q(15.0, 42.6), q(16.4, 38.6)),
        bd.Spline(q(16.4, 38.6), q(16.0, 36.2), q(14.2, 35.0), q(11.4, 35.2), q(8.2, 36.8)),
        bd.Spline(q(8.2, 36.8), q(5.8, 33.0), q(6.4, 26.0), q(8.8, 18.0), q(9.6, 11.6)),
        bd.Line(q(9.6, 11.6), q(-8.6, 11.6)),
    ]
    head = bd.extrude(bd.Face(bd.Wire(edges)), amount=5.6, both=True)

    # Taper the muzzle in plan: full width at the neck, narrow at the nose.
    plan = bd.Polygon(
        (-12.0, -5.6), (3.0, -5.6), (18.0, -2.4), (18.0, 2.4), (3.0, 5.6), (-12.0, 5.6),
        align=None,
    )
    head = head & bd.extrude(plan, amount=70.0)

    # Round the head's long edges so it catches a highlight instead of a facet line.
    head = bd.fillet(head.edges().filter_by(lambda e: e.length > 6.0), radius=0.9)

    eyes = [bd.Pos(8.6, y, 48.6) * bd.Sphere(1.5) for y in (-4.6, 4.6)]
    head = head - eyes
    return finish(base + head, "knight")


# ---- models --------------------------------------------------------------------

@model
def pawn():
    return pawn_body()


@model
def rook():
    return rook_body()


@model
def knight():
    return knight_body()


@model
def bishop():
    return bishop_body()


@model
def queen():
    return queen_body()


@model
def king():
    return king_body()


@model
def chess_set():
    """The six pieces in a row, 45 mm apart, for one GLB with a node per piece."""
    parts = []
    makers = [pawn, rook, knight, bishop, queen, king]
    for index, maker in enumerate(makers):
        placed = bd.Pos(45.0 * index, 0, 0) * maker().shape
        placed.label = maker.__name__
        placed.color = IVORY
        parts.append(placed)
    return bd.Compound(children=parts, label="chess_set")


if __name__ == "__main__":
    pawn()
    rook()
    knight()
    bishop()
    queen()
    king()
    chess_set()
