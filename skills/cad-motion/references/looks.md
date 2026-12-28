# Looks that have been built

Each entry says what the look is, how it is made, and the detail that made it work. The project
it was built in is named in brackets. Only `chess-title-open-v5` is in this repository, at
`projects/chess-pieces/title-open`; for the others, build from the description.

## Film look (chess-title-open, v2, v4, v5)

Low key, one warm key light, teal tube and amber window as rectangular area lights you can see
in frame, a dark floor. Post chain: depth of field from the depth texture, bloom from a
downsample-and-blur chain, grade, grain, then 2.39 letterbox bars and titles as HTML above.
Slow motion is a time map from film time to scene time with a ramp in and out; the title lands
once the motion has slowed.

## Hologram wireframe (chess-title-open-v3)

Pieces dither away (a screen-door threshold that rises over time) while a bloomed wireframe of
the same mesh fades up, so the outline stays readable as the solid goes. One army only keeps
the frame from filling with lines.

## Marks on a grid (led-statue-test: amber dots, red sign, white dashes, ASCII)

A full-screen pass divides the frame into cells. Each cell reads how bright the statue is
under it and draws one mark sized by that value: a dot that swells, a square lamp that is on
or off, a dash that widens, or a character picked from a ramp (`" .:~^!7?JY5PGB#&@"`) drawn
once into a strip texture. Depth pushes rows of marks upward where the statue is nearer, so
the grid bends over the form.

- A sweep line turns marble into marks left to right, then the bend comes in.
- ASCII needs a fixed mip level when sampling the strip (`textureLod`), or faint boxes show
  at cell edges, and a cell taller than wide.
- At a strong bend, rows of characters get cut where depth jumps. Lower the bend or accept it.

## Ground: dark or paper (led-statue-test)

Dark: marks are lamps, they bloom. Paper: marks are ink. The pass writes ink colour and
coverage, and the last pass lays it over a procedural sheet (woven stock, a tilted pencil
grid, small mono captions leaning with it). On paper the mark follows darkness instead of
brightness, only inside the statue's depth mask, with a little ink everywhere on the statue
so the lit side keeps its outline. No bloom, no floor.

## Heavy wave (led-statue-test, style "wave")

The picture is thrown up and down in narrow stripes, each stripe the opposite way to its
neighbour, so edges tear into spikes. Each stripe is smeared along its length, and coloured by
which way the surface faces (up or down, from the depth gradient) through a banded
teal-white-amber ramp, which reads as chrome under strip lights.

- Scale the throw to the size of the object in frame. Too much and the form is gone; the
  object should still read as itself at full strength.
- Hide the floor: anything with depth gets thrown too, and a spiky horizon ruins it.

## Web (led-statue-test, style "web")

About 26,000 points scattered evenly over the mesh (area-weighted, seeded) joined to near
neighbours, plus a few hundred larger nodes each with a burst of lines to points around it.
Drawn as additive lines and dots over the statue in black, lit by the key light so the lit
side is dense and bright. A few points fly far out along their normal (a steep power of their
seed), more of them above a line that travels down from the crown, so the head comes loose.

- Two nearest neighbours plus two further off gives a net that crosses itself. Nearest
  neighbours alone make clumps.
- Thin what flies out, or the loose region burns to white.
- Keep the marble underneath at about one percent so the form is felt, not seen.

## Lens and menu ground (rook-menu)

The last pass is a lens. For each pixel of the frame it works out where a barrel-distorting
lens looked (radius scaled by `1 + k1 r^2 + k2 r^4`), with red and blue bent slightly
differently for colour fringes, and corners darkened. The 3D picture (object, practicals,
shadow, with alpha) is composited there over a ground drawn in the same pass, so the ground
bends too: a lattice of tiny round-ended crosses (the signed distance to two capsules), faint
rules that show the bend, a dial behind the object, and the tint the practicals throw on the
wall (their positions are projected each frame and passed in).

- Edges soften with `fwidth`, because the lens squeezes the pattern several times over
  towards the corners.
- Practicals on white need saturated mid tones and a multiplied tint around them; a hot core
  vanishes into the wall.
- Menu type sits above the canvas and is not bent.

## Adding a look

Give it an entry in the styles table and its own pass, share the sweep and depth helpers, and
add it to the root variable's options. Then shoot every combination on one sheet: a new look
often breaks an old one (a shared default, a caption now under the object).
