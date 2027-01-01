# Transcriber

A website that turns a recording of a single instrument into sheet music. Set a
tempo, record yourself playing, and the music appears on the page.

## Features
- Records in the browser, with a one-bar count-in and an optional click
- Tap tempo, for when you don't know the BPM
- Writes notes and rests, including triplets, swing, dotted and syncopated rhythms
- Transposes for B♭, E♭ and F instruments, with the right clef and key signature
- Plays the sheet music back and highlights each note

## Run it
You need Python 3.

    python -m pip install librosa music21 flask verovio
    python app.py

Then open http://localhost:5000 in your browser and allow the microphone.

## Tips
- Play one note at a time. Chords aren't supported.
- Start on beat 1, right after the count-in.
- Choose the key in concert pitch. The page shows the key your instrument reads.
- Recordings can be up to 60 seconds long.

## How it works
| File | What it does |
|---|---|
| `app.py` | Runs the website |
| `notes.py` | Finds the pitch, start and end of each note |
| `rhythm.py` | Turns those times into note lengths |
| `sheet.py` | Builds the sheet music |
| `instruments.py` | Lists the instruments and how each one transposes |
| `templates/`, `static/` | The page, recorder and playback |

## Planned
- 6/8 and other compound time signatures
- Sixteenth-note triplets and shorter rests
- Larger music on phones
- Putting the website online
