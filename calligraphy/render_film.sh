#!/bin/sh
# Renders the film in one-minute pieces, four at a time. Safe to stop and run again.
# render_film.sh NOTES SEAL_FONT PIECES_DIR
mkdir -p "$3"
export OMP_NUM_THREADS=1
seq 0 60 1740 | xargs -P4 -I{} sh -c 'n=$(printf %04d {}); [ -f "$2/$n.mp4" ] || { python3 brush.py --plan film --start {} --seconds 60 --crf 19 --width 1920 --notes "$0" --seal-font "$1" --out "$2/$n.part.mp4" && mv "$2/$n.part.mp4" "$2/$n.mp4"; }' "$1" "$2" "$3"
