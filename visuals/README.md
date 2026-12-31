# Visuals

A photorealistic handpan with singing bowls, drawn in Blender Cycles from Python.
Each note lights its own tone field. In the `sand` look the raked rings move with the
recording itself; in the `water` look each note sends a ring across the surface.

    pip install -r requirements.txt        # Python 3.13
    python scene.py sand sample-notes.json still.png 1920 1080 48 54.4
    python scene.py water sample-notes.json frames 1280 720 24 49.5 61.5 24

- Looks: `water`, `sand`, `candle`. Blender makes moving clips of `water`; `live.py` makes the `sand` videos.
- The last number of a still is the moment in the music, in seconds. A clip takes start, end and frames per second.
- The sound file, such as `sample.mp3`, must sit next to `sample-notes.json`; ffmpeg is needed to read it.
- In the `water` look, the rings show the timing, strength and pitch of the notes. Their size is drawn larger than real life.

## How sound becomes ripples

`sound.py` measures how loud each handpan note and its first two overtones are at every
moment of the recording, and turns that into the height of the sand:

    h(x, t) = sum of A * loudness_j(t - x/VG) * (250/f_j)^0.7 * cos(2 pi f_j (t/1000 - x/C))

- Double the pitch gives half the ring spacing: 250 Hz makes rings 7.2 cm apart, 999 Hz makes them 1.8 cm apart.
- Each ring rises and falls at the note's own frequency, slowed 1000 times.
- Notes that ring together add up. Speed and height are chosen for looks.

## Sand, rocks, bowls and wind

`field.py` holds the sand as a height map, one point every 2 mm.

- The rings from the handpan bend into the raked rings around each rock and bowl. A faint echo comes back from each of them, and the sand behind them is calmer.
- The wind flows around the handpan like air around a dome. Now and then, timed to the airy sounds in the music, it carries a thin veil of sand and softens the lines. The next notes draw them again.

## Hours of video

`live.py` paints the moving sand, wind, misty mountains and dust onto layers that Blender renders once, with a fixed camera:

    python scene.py sand notes.json layers 1920 1080 24 plates
    python live.py layers notes.json out.mp4 0 90 24 30,50,71

The last three numbers are the seconds at which dawn turns to noon, noon to sunset and sunset to moonlight.
Without them the changes come at 25, 50 and 75 minutes and take ten minutes each.
`film.py` makes a long video in parts, several at a time, and joins them. Run it again to carry on after a stop:

    python film.py layers notes.json music.flac out.mp4 5400

It works out slope, self-shadow and line of sight for the rings. Compared with
full Blender frames at 960x540, sand pixels correlate at 0.92 at dawn and 0.91 at sunset, and at 0.78 at noon and
0.76 in moonlight, where the rings have less contrast.

## Sand garden studio

`garden/` is a web page for trying the scene by hand. `garden.js` draws the garden with three.js, using the same
rules for ripples, echoes and wind as the video and the same colour table. `app.js` holds the controls. Put a `music.mp3`
that matches `notes.json` next to `index.html` and serve the folder with any web server. Tapped notes are made in the browser.
