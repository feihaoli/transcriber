import io
import os
import socket
import sys
from pathlib import Path

import librosa
import verovio
from flask import Flask, jsonify, render_template, request
from music21.musicxml.m21ToXml import GeneralObjectExporter

from instruments import INSTRUMENTS, find_instrument
from notes import find_notes
from rhythm import find_rhythm
from sheet import beats_in_bar, make_sheet, written_key

PORT = 5000
MAX_SECONDS = 60
TIME_SIGNATURES = ["4/4", "3/4", "2/4"]
KEYS = {  # concert pitch
    "C": "C major / A minor",
    "D-": "D♭ major / B♭ minor",
    "D": "D major / B minor",
    "E-": "E♭ major / C minor",
    "E": "E major / C♯ minor",
    "F": "F major / D minor",
    "F#": "F♯ major / D♯ minor",
    "G": "G major / E minor",
    "A-": "A♭ major / F minor",
    "A": "A major / F♯ minor",
    "B-": "B♭ major / G minor",
    "B": "B major / G♯ minor",
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024


def draw(score):
    """Draw a music21 score.

    Returns a list of SVG images, one per page, and a list of moments saying which
    notes to light up and when, in beats.
    """
    xml = GeneralObjectExporter().parse(score).decode("utf-8")
    # Flask handles each request in its own thread, and verovio forgets where its
    # music fonts are in new threads, so tell it every time
    toolkit = verovio.toolkit(False)
    toolkit.setResourcePath(str(Path(verovio.__file__).parent / "data"))
    toolkit.setOptions({
        "scale": 45,
        "pageWidth": 2000,
        "adjustPageHeight": True,
        "header": "none",
        "footer": "none",
        "svgViewBox": True,  # lets the page resize the music to fit
    })
    if not toolkit.loadData(xml):
        raise ValueError("verovio could not read the score")
    pages = [toolkit.renderToSVG(n + 1) for n in range(toolkit.getPageCount())]
    moments = [
        {"beat": m["qstamp"], "on": m.get("on", []), "off": m.get("off", [])}
        for m in toolkit.renderToTimemap()
    ]
    return pages, moments


def list_sounds(rhythm):
    """Say what to play back: pitch in Hz as it was heard, start and length in beats."""
    sounds = []
    beat = 0
    for name, beats in rhythm:
        if name != "rest":
            sounds.append({
                "hz": float(librosa.note_to_hz(name)), "beat": float(beat), "beats": float(beats),
            })
        beat += beats
    return sounds


def error(message, status=400):
    return jsonify(error=message), status


@app.get("/")
def home():
    return render_template(
        "index.html", instruments=INSTRUMENTS, keys=KEYS,
        time_signatures=TIME_SIGNATURES, max_seconds=MAX_SECONDS,
    )


@app.post("/transcribe")
def transcribe():
    bpm = request.form.get("bpm", type=int)
    time_signature = request.form.get("time_signature")
    key_name = request.form.get("key")
    instrument = find_instrument(request.form.get("instrument"))
    recording = request.files.get("audio")

    if bpm is None or not 30 <= bpm <= 240:
        return error("Choose a tempo between 30 and 240.")
    if time_signature not in TIME_SIGNATURES or key_name not in KEYS:
        return error("That time signature or key isn't supported.")
    if instrument is None:
        return error("Choose an instrument from the list.")
    if recording is None:
        return error("No recording was received.")

    try:
        audio, sr = librosa.load(io.BytesIO(recording.read()), duration=MAX_SECONDS)
    except Exception:
        app.logger.exception("Could not read the recording")
        return error("The recording couldn't be read.")

    # the pitch detector needs a little audio to work with
    notes = find_notes(audio, sr) if len(audio) > sr / 4 else []
    rhythm = find_rhythm(notes, bpm, int(beats_in_bar(time_signature)))
    if not rhythm:
        return error("No notes were heard. Try playing closer to the microphone.", 422)

    semitones, clef_name = instrument
    score = make_sheet(
        rhythm, bpm, time_signature, key_name, semitones=semitones, clef_name=clef_name
    )
    reads_in = KEYS[written_key(key_name, semitones).tonic.name]
    pages, moments = draw(score)
    return jsonify(
        pages=pages, moments=moments, sounds=list_sounds(rhythm), bpm=bpm, written_key=reads_in
    )


@app.errorhandler(413)
def too_large(_):
    return error("That recording is too long.", 413)


if __name__ == "__main__":
    # Windows lets two copies share a port, and the old one keeps answering.
    # (The reloader runs this file again in a second process, so skip the check there.)
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        with socket.socket() as test:
            test.settimeout(1)
            if test.connect_ex(("127.0.0.1", PORT)) == 0:
                sys.exit(f"Port {PORT} is already in use. Is another copy of the site running? "
                         "Stop it with Ctrl+C in its terminal, then try again.")

    # pick up code and page changes without a restart
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.run(host="127.0.0.1", port=PORT, use_reloader=True)
