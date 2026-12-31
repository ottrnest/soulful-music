# Handpan studio

A music editor that runs in the browser. Cut, move, fade and layer clips, shape the texture on a drawn handpan, and save MP3 or WAV.

- `index.html`, `app.js`: the page and the editor
- `engine.js`: the sound (texture controls, reverb, echo, built-in layers)
- `encode.js`, `lame.min.js`: file saving. `lame.min.js` is [lamejs](https://www.npmjs.com/package/lamejs) 1.2.1, LGPL
- `music.json`, `music/`: the samples it offers. The last one in the list opens first. The MP3s are too big for this repository, so put your own in `music/` with the names listed, or use Open music in the app

To run it: `python3 -m http.server` in this folder, then open the address it prints. Saving a file needs the version hosted on claude.ai.
