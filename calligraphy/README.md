# Calligraphy: 寧靜 in ink

Ancient forms of 寧 and 靜 bloom in ink on rice paper, breathe slowly, and darken with each handpan note.

    pip install -r requirements.txt   # ffmpeg is also needed
    python ink.py --look parts --notes notes.json --audio track.mp3 --seal-font seal.ttf --out clip.mp4

Looks: `parts`, `melt`, `pair`, `close`, `echo`, `dusk`. Add `--still 12` to save one frame. The notes file is written by the music generator.

## Glyph sources

- Oracle bone: Oracular 鏡原甲骨文 by Peichao Qin, SIL OFL 1.1 (`fonts/`).
- Small seal: 全字庫說文解字 from CNS11643 (https://www.cns11643.gov.tw), Taiwan open government data, credit required. Not included here; npm package `@fontpkg/ebas` carries it. Check the licence at the source before publishing a video.
- `ancient-forms.png` marks the periods that are attested but still need an image.

Use 寧, not 宁: before simplification 宁 was a separate character, read zhù, meaning to store.
