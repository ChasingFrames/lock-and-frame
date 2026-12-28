# Script, Lock & Frame

Mark up anything that does not sound like you. The code at the end of each line is its ID.

## Open

**0:01** Can you move a camera around 3D objects inside Hyperframes? That's what I wanted to find out. `open`

## How it works

**0:10** So here's how it works. Text to CAD builds the pieces. Blender figures out how they move. I frame the camera. And Hyperframes makes the video. `map`

**0:21** I call it Lock and Frame. `name`

**0:23** The lights and the colors are all written in a three JS scene file, inside a sandbox. `three`

## GLB objects

**0:30** First, I needed something to point a camera at. A GLB is just a 3D model saved in one file. These chess pieces started as code. I used text to CAD, an open source project by earth to Jake. `cad1`

**0:43** The ball is sliced into forty seven shards, so it looks solid, right up until it breaks. `cad2`

## Blender physics

**0:51** I tried animating the physics myself in three JS, but I could not get it right. It looked like jello, and the pieces did not feel like they had any weight. So I figured, let Blender lock it in, and I will just move the camera. `sim0`

**1:06** Then I needed them to move. Blender runs the physics in the background, and writes down where every piece is, moment by moment. `sim1`

**1:14** I connected Claude to Blender with an MCP server, so it could bake the simulation inside Blender and check it. `sim1b`

**1:22** It did not work the first time. The pieces popped apart, and they kept on rolling. A tiny lift and some damping fixed it. `sim2`

## Camera rig: camera control

**1:31** Now here's the part I care about. Hyperframes shows me the video, but I wanted to grab the camera. `rig1`

**1:38** I am a visual person, and waiting for a render in Blender would take too long. That is why I went the route of building it in three JS. `rig0`

**1:48** I built this camera rig with Claude Fable five point one. `rig3`

**1:53** It's a little web page that loads the same GLB files as the film. Same pieces, same lights, same lens. `rig2`

**2:00** This is my playground. I can try any angle I want in here, and nothing changes in the video until I hit save. `rig4`

## Camera rig: one simulation, any camera

**2:09** And this is really about camera control. `ctl1`

**2:13** I play with the camera in there, then I bring that move back into Hyperframes. It's kind of a dirty way to export, but it works. `ctl2`

**2:21** I move the camera, and that tells Hyperframes what to render. If I don't like the angle, I go back and move it again. The physics never changes, because I picture locked the physics with Blender. `ctl3`

## Camera rig: flying it

**2:36** And this is the best part. I drag, and the camera swings around the board. I can keep going, all the way around to the other side. `fly1`

**2:45** Drag down, and now I'm looking from up top. Drag up, and I'm low again, right at the table. `fly2`

**2:52** Scroll, and I push in, right into the pieces. Right drag slides the frame over. `fly3`

**2:58** Then there's my lens, my blur, and my focus. Just like being on set. `fly4`

## Camera rig: keys and playback

**3:05** Once I find a frame, I set a key. Then I jump ahead in time, move the camera somewhere new, and set another one. And one more. `key1`

**3:15** Hit play, and the camera travels between them. `key2`

## The move inside HyperFrames

**3:22** Now here's how it goes hand in hand. When I hit save, the rig writes those keys into one small file. Hyperframes reads that same file. `film1`

**3:33** So this is Hyperframes playing my camera move. Same objects, new angles, and I never went back into Blender. `film2`

## Same look, preview and live colors

**3:44** If you saw my lighting video, this is the same look. The color, the light and the halation all come from a film I shot. `look0`

**3:52** Hyperframes draws every frame in the browser. The teal tube, the amber window, the depth of field. If I want to change a light, I change it, and I see it right there. `look`

**4:03** What is really happening is that Claude Code changes the sandbox's three JS file, and Hyperframes reloads it. `code1`

**4:11** So I can try any color. The tube, and the window in the back, as many times as I want. `code2`

## Close and credits

**4:19** So can you move a camera around GLB objects in Hyperframes? The answer is yes. You need a rig to grab it with, but once you have one, it feels a lot like being on set. `end1`

**4:31** The skill and the whole workflow are in the repo on my GitHub, linked below. And if you know a better way to do this, let me know in the comments. `end2`
