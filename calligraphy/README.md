# Calligraphy: 寧靜 in ink

Ancient forms of 寧 and 靜 bloom in ink on rice paper, breathe slowly, and darken with each handpan note.

    pip install -r requirements.txt   # ffmpeg is also needed
    python brush.py --notes notes.json --audio track.flac --seal-font seal.ttf --out sample.mp4
    sh render_film.sh notes.json seal.ttf pieces/   # the 30-minute video, in one-minute pieces without sound

- `brush.py` writes each word with a moving brush. Stroke centre lines are traced from the sourced glyphs. Stroke order, pressure and dry streaks are our interpretation.
- `SLOW` sets the pace of the brush. `wisps()` and `smoke()` draw the ink that drifts off the strokes.
- `Creature` draws the small fish and birds. `flow()` carries a fading word's ink to the next one. `on_note()` places each touch of the brush on a strike or chord.
- `SCENES` in `brush.py` holds the order of the words and how long each one rests. `hand()` holds the handwriting motion.
- `ink.py` is the first version, where the ink only blooms. Looks: `film`, `parts`, `melt`, `pair`, `close`, `echo`, `dusk`.

The notes file is written by the music generator.

## Fonts and glyph sources

- Captions: Noto Serif TC and EB Garamond, SIL OFL 1.1, cut down to the characters used (`fonts/`).
- Oracle bone: Oracular 鏡原甲骨文 by Peichao Qin, SIL OFL 1.1 (`fonts/`).
- Small seal: 全字庫說文解字, offered on https://www.cns11643.gov.tw. Checked 2026-12-31: the site's license page (pageView.jsp?ID=59) allows products made with the site's fonts if the source is credited, but its list of font files names only the Song and Kai fonts, not this one. Credit line: 數位發展部，CNS11643中文標準交換碼全字庫網站，https://www.cns11643.gov.tw。 The font is not included here; npm package `@fontpkg/ebas` carries it.
- `ancient-forms.png` marks the periods that are attested but still need an image.

Use 寧, not 宁: before simplification 宁 was a separate character, read zhù, meaning to store.
