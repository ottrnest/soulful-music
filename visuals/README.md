# Visuals

A photorealistic handpan with singing bowls, drawn in Blender Cycles from Python.
Each note lights its own tone field. In the `sand` look the raked rings move with the
recording itself; in the `water` look each note sends a ring across the surface.

    pip install -r requirements.txt        # Python 3.13
    python scene.py sand sample-notes.json still.png 1920 1080 48 54.4
    python scene.py sand sample-notes.json frames 1280 720 24 49.5 61.5 24

- Looks: `water`, `sand`, `candle`. Moving clips work with `water` and `sand`.
- The last number of a still is the moment in the music, in seconds. A clip takes start, end and frames per second.
- `sample.mp3` must sit next to `sample-notes.json`; ffmpeg is needed to read it.
- In the `water` look, the rings show the timing, strength and pitch of the notes. Their size is drawn larger than real life.

## How sound becomes ripples

`sound.py` measures how loud each handpan note and its first two overtones are at every
moment of the recording, and turns that into the height of the sand:

    h(x, t) = sum of A * loudness_j(t - x/VG) * (250/f_j)^0.7 * cos(2 pi f_j (t/1000 - x/C))

- Double the pitch gives half the ring spacing: 250 Hz makes rings 7.2 cm apart, 999 Hz makes them 1.8 cm apart.
- Each ring rises and falls at the note's own frequency, slowed 1000 times.
- Notes that ring together add up. Speed and height are chosen for looks.

## Hours of video

`live.py` paints the moving sand onto layers that Blender renders once, with a fixed camera:

    python scene.py sand sample-notes.json layers 1920 1080 32 plates
    python live.py layers sample-notes.json out.mp4 0 80 24 44 66

Run `scene.py` a second time with `moon` in place of `plates` to add the moonlight layers.
Two more numbers after the frame rate set when the sunset starts and ends, in seconds.

It works out slope, self-shadow and line of sight for the rings in each frame. Compared with
a full Blender frame at 640x360, sand pixels correlate at 0.965 and differ by about 6 levels out of 255.
