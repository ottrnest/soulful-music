# Visuals

A photorealistic handpan with singing bowls, drawn in Blender Cycles from Python.
Each note lights its own tone field and sends a ring across the water, using the
event file saved next to each music sample.

    pip install -r requirements.txt        # Python 3.13
    python scene.py water notes.json still.png 1920 1080 48 54.4
    python scene.py water notes.json frames 1280 720 24 49.5 61.5 24

- Looks: `water`, `sand`, `candle`. The moving clip works with `water` only so far.
- The last number of a still is the moment in the music, in seconds. A clip takes start, end and frames per second.
- The rings show the timing, strength and pitch of the notes. Their size is drawn larger than real life.
