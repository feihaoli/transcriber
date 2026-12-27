# Transcriber

Turns a recording of a single instrument into note names and rhythms.

## Current features
- Pitch detection with librosa
- Note lengths in beats, based on a set BPM

## Planned
- Sheet music output with music21
- Transposition for Bb and Eb instruments
- Recording in the browser

## Run it
    python -m pip install librosa
    python main.py

Put a recording named `scale.wav` in the folder first.