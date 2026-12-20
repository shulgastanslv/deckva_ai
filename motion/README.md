# Deckva — Still a 5K.

Open `index.html` locally to play the film and browse all ten four-slide carousels. The gallery needs no server. `Deckva.mp4` is the 30-second widescreen master, `Side-A.wav` is the original stereo cue with interface sounds, `frames.jpg` is the storyboard, `intro.jpg` shows the input animation, and `covers.jpg` shows the ten covers.

## Edit and rebuild

`decks.json` holds the English copy, line breaks, brand names, photo IDs and layout choices. Each `photo` number identifies a JPEG in `assets` (e.g. `5` → `05.jpg`). Replace images or edit the text, retaining the slide count and the title line breaks for each layout. `carousels.py` takes colours from `../app/styles/s_<style>/<style>.css` and recreates the layouts for the film. These are standalone templates, not additional styles registered in the application.

From the repository root, in an environment with Python, Pillow, NumPy, SciPy, skia-python and imageio-ffmpeg:

```powershell
python motion/carousels.py
python motion/score.py
python motion/film.py --proof
python motion/film.py
```

The renderer also recognises packages installed locally in `motion/.deps` for Skia and FFmpeg. Use `python motion/film.py --resume` only after an interruption with unchanged sources. The normal render replaces all cached segments. `motion/.work` is disposable.

- `film.py`: 1920 × 1080 at 60 fps. `scenes.py` draws the shots, using Inter Bold for motion titles and retaining the original type treatments on the cards. The input uses the supplied UI crop (`assets/composer.png`) and an animated text layer. The editor is an illustration, not a screen recording.
- `timing.py`: the prompt, key taps and cut markers are in seconds. A 100 ms pickup precedes the first beat.
- `score.py`: **Side A**, 120 BPM, 48 kHz stereo. Bass, drums, synths and effects are generated locally, with no audio or video samples from the reference clip.
- `carousels/`: numbered 1080 × 1350 JPEGs, in posting order.
- `assets/photos.json`: [Unsplash](https://unsplash.com/license) source URLs. Review any necessary model, trademark or property permissions before paid advertising. The Deckva mark comes from [deckva.by](https://deckva.by/). Typefaces are from Google Fonts; OFL notices are included with the fonts.
