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
moment of the recording. Sand at distance x shows the sound that left the steel x/V seconds
earlier, slowed 120 times so the eye can follow:

    height(x, t) = sum of A * loudness_j(s) * (250/f_j)^0.7 * cos(2 pi f_j s / 120),  s = t - x/V

Double the pitch gives half the ring spacing: 250 Hz makes rings 7.2 cm apart, 999 Hz makes
them 1.8 cm apart. Notes that ring together add up. Speed and height are chosen for looks.
