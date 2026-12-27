# Script, Lock & Frame

Mark up anything that does not sound like you. The code at the end of each line is its ID.

## Open

**0:01** Can you move a camera around 3D objects inside Hyperframes? That's what I wanted to find out. `open`

## How it works

**0:10** So here's how it works. Text to CAD builds the pieces. Blender figures out how they move. I frame the camera. And Hyperframes makes the video. `map`

**0:21** I call it Lock and Frame. `name`

## GLB objects

**0:24** First, I needed something to point a camera at. A GLB is just a 3D model saved in one file. These chess pieces started as code. I used text to CAD, an open source project by earth to Jake. `cad1`

**0:38** The ball is sliced into forty seven shards, so it looks solid, right up until it breaks. `cad2`

## Blender physics

**0:48** I tried animating the physics myself. Then I figured, let Blender lock it in, and I'll just move the camera. `sim0`

**0:56** Then I needed them to move. Blender runs the physics in the background, and writes down where every piece is, moment by moment. `sim1`

**1:04** It did not work the first time. The pieces popped apart, and they kept on rolling. A tiny lift and some damping fixed it. `sim2`

## Camera rig: how it gets made

**1:14** Now here's the part I care about. Hyperframes shows me the video, but I wanted to grab the camera. `rig1`

**1:21** I built this camera rig with Claude Fable five point one. `rig3`

**1:25** It's a little web page that loads the same GLB files as the film. Same pieces, same lights, same lens. `rig2`

## Camera rig: flying it

**1:34** And this is the best part. I drag, and the camera swings around the board. I can keep going, all the way around to the other side. `fly1`

**1:44** Drag down, and now I'm looking from up top. Drag up, and I'm low again, right at the table. `fly2`

**1:51** Scroll, and I push in, right into the pieces. Right drag slides the frame over. `fly3`

**1:57** Then there's my lens, my blur, and my focus. Just like being on set. `fly4`

## Camera rig: keys and playback

**2:04** Once I find a frame, I set a key. Then I jump ahead in time, move the camera somewhere new, and set another one. And one more. `key1`

**2:13** Hit play, and the camera travels between them. `key2`

## The move inside HyperFrames

**2:20** Now here's how it goes hand in hand. When I hit save, the rig writes those keys into one small file. Hyperframes reads that same file. `film1`

**2:32** So this is Hyperframes playing my camera move. Same objects, new angles, and I never went back into Blender. `film2`

## Same look, then HyperFrames preview

**2:42** If you saw my lighting video, this is the same look. The color, the light and the halation all come from a film I shot. `look0`

**2:51** Hyperframes draws every frame in the browser. The teal tube, the amber window, the depth of field. If I want to change a light, I change it, and I see it right there. `look`

## Speed

**3:02** So how much faster is it? On my machine, one Cycles test frame took about eight and a half seconds. For the whole shot, that's around forty minutes. `speed1`

**3:13** Eevee, the faster engine in Blender, would take about three. Hyperframes exported the finished shot in thirty three seconds. A quick disclaimer. The looks aren't matched, so take those as ballpark numbers. `speed2`

## Close

**3:28** So can you move a camera around GLB objects in Hyperframes? Yes. You need a rig to grab it with, but once you have one, it feels a lot like being on set. `end1`

**3:39** The write up and the project are linked below. And let me know in the comments what I should smash next. `end2`
