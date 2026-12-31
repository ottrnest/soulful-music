# Handpan music

Handpan and singing bowl music synthesised from scratch, tuned so the note B lands on 999 Hz.

    pip install -r requirements.txt
    python3 handpan.py 200 out.wav        # endless calm music: seconds, output, optional seed
    python3 dark_to_light.py out.wav      # composed 4:10 piece, also writes out-notes.json
    python3 stillness.py out.wav          # calm 30-minute piece, also writes notes and sections
    python3 stillness.py out.wav 7 90     # the 90-minute version, with extra melodies
    python3 shelter.py out.wav            # 4-minute lullaby sketch over a resting heartbeat

`out-notes.json` lists the time, pitch and strength of every event, for syncing visuals.
Audio files are ignored by git because they are large; run the scripts to make them.
