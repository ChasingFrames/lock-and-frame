# Script, Lock & Frame

Mark up anything that does not sound like you. The code at the end of each line is its ID.

## Open

**0:01** I wanted to see if you can move a camera around GLB objects in Hyperframes, and it turns out you can, to a degree. `open`

## How it works

**0:10** So here's how it works. Text to CAD builds the pieces. Blender figures out the physics. I frame the camera. And Hyperframes makes the video. `map`

**0:21** I call it Lock and Frame. `name`

**0:23** The lights and the colors are all written in a single three JS scene file. That file is my set. `three`

## GLB objects

**0:32** First, I needed something to point a camera at. A GLB is just a 3D model saved in one file. These chess pieces started as code. I used text to CAD, an open source project by earth to Jake. `cad1`

**0:45** The ball is sliced into forty seven shards, so it looks solid, right up until it breaks. `cad2`

## Blender physics

**0:53** I tried animating the physics myself in three JS, but I could not get it right. It looked like jello, and the pieces did not feel like they had any weight. So I figured, let Blender lock it in, and I will just move the camera. `sim0`

**1:08** Then I needed them to move. Blender runs the physics in the background, and writes down where every piece is, moment by moment. `sim1`

**1:16** I connected Claude to Blender with an MCP server, so it could bake the simulation inside Blender and check it. `sim1b`

**1:24** It did not work the first time. The pieces popped apart, and they kept on rolling. A tiny lift and some damping fixed it. `sim2`

## Camera rig: camera control

**1:33** Now here's the part I care about. Hyperframes shows me the video, but I wanted to grab the camera. `rig1`

**1:40** I am a visual person, and waiting for a render in Blender would take too long. That is why I went the route of building it in three JS. `rig0`

**1:50** I built this camera rig with Claude Fable five point one. `rig3`

**1:54** It's a little web page that loads the same GLB files as the film. Same pieces, same lights, same lens. `rig2`

**2:02** This is my playground. I can try any angle I want in here, and nothing changes in the video until I hit save. `rig4`

## Camera rig: one simulation, any camera

**2:11** And this is really about camera control. `ctl1`

**2:15** The physics never changes, because I picture locked the physics with Blender. `ctl3`

## Camera rig: flying it

**2:22** So here's how the rig works. First I find my frame. I drag to swing around the board, scroll to push in, and set my lens and focus, just like being on set. `fly1`

## Camera rig: keys and playback

**2:34** Then I set a key. I jump ahead, move the camera, set another one, and the camera travels between them. `key1`

## The move inside HyperFrames

**2:44** When I like it, I hit save. The rig writes those keys into one small file, Hyperframes reads it, and that's my shot in the video. It's kind of a dirty way to export, but it works. `film1`

## Same look, preview and live colors

**3:00** If you saw my lighting video, this is the same look. The color, the light and the halation all come from a film I shot. `look0`

**3:08** Hyperframes draws every frame in the browser. The teal tube, the amber window, the depth of field. If I want to change a light, I change it, and I see it right there. `look`

**3:19** What is really happening is that Claude Code changes the three JS scene file, and Hyperframes reloads it. `code1`

**3:27** So I can try any color. The tube, and the window in the back, as many times as I want. `code2`

**3:33** And it's not just color. I can turn the window off and let the tube carry the shot, or kill the tube and keep only the window. `code3`

## Close and credits

**3:43** So can you move a camera around GLB objects in Hyperframes? The answer is yes, to a degree. You need a rig to grab it with, but once you have one, it feels a lot like being on set. `end1`

**3:56** The skill and the whole workflow are in the repo on my GitHub, linked below. And if you know a better way to do this, let me know in the comments. `end2`
