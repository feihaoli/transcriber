import librosa
import numpy as np

BPM = 120  # set to your metronome speed
GRID = 0.25  # shortest note length in beats (0.25 = sixteenth note)
MIN_REST = 0.5  # silences shorter than this many beats count as part of the note
VOLUME = 0.15  # ignore anything quieter than 15% of the loudest moment
CONFIDENCE = 0.5  # how sure the pitch detector must be that a note is a real note
MIN_FRAMES = 4  # ignore blips shorter than this (about 0.09 seconds)
DIP = 0.5  # volume must drop to half for a repeated note to count as new

HOP = 512  # audio samples per pitch frame
FINE_HOP = 128  # audio samples per frame when looking for short volume dips


def find_repeats(volume, start, end):
    """Find where a held pitch is really the same note played again.

    Returns the times (in fine frames) of volume dips between start and end.
    """
    dips = []
    margin = MIN_FRAMES * HOP // FINE_HOP
    i = start + margin
    while i < end - margin:
        before = volume[max(start, i - margin):i].max()
        after = volume[i + 1:i + 1 + margin].max()
        if volume[i] < DIP * min(before, after):
            # move to the bottom of the dip
            low = i + int(np.argmin(volume[i:i + margin]))
            dips.append(low)
            i = low + margin
        else:
            i += 1
    return dips


def trim_fade(volume, start, end):
    """Move a note's end back to where it drops below half its usual volume.

    This stops the echo after a note from being counted as part of it.
    """
    level = np.median(volume[start:end])
    loud = np.flatnonzero(volume[start:end] > level * 0.5)
    return start + int(loud[-1]) + 1


def find_notes(audio, sr):
    """Return a list of (name, start, end), with times in seconds."""
    pitches, voiced, confidence = librosa.pyin(
        audio, sr=sr, hop_length=HOP,
        fmin=librosa.note_to_hz("C2"),
        fmax=librosa.note_to_hz("C7"),
    )
    loudness = librosa.feature.rms(y=audio, hop_length=HOP)[0]
    # a short window, so the brief gap between repeated notes is visible
    fine = librosa.feature.rms(y=audio, frame_length=512, hop_length=FINE_HOP)[0]
    threshold = loudness.max() * VOLUME

    names = [
        librosa.hz_to_note(pitch, unicode=False) if v and volume > threshold else None
        for pitch, v, volume in zip(pitches, voiced, loudness)
    ]

    notes = []
    start = 0
    for i in range(1, len(names) + 1):
        if i < len(names) and names[i] == names[start]:
            continue
        # frames start to i - 1 all have the same name
        long_enough = i - start >= MIN_FRAMES
        if names[start] and long_enough and np.median(confidence[start:i]) > CONFIDENCE:
            ratio = HOP // FINE_HOP
            dips = find_repeats(fine, start * ratio, i * ratio)
            edges = [start * ratio] + dips + [i * ratio]
            for a, b in zip(edges, edges[1:]):
                b = trim_fade(fine, a, b)
                notes.append((names[start], a * FINE_HOP / sr, b * FINE_HOP / sr))
        start = i
    return notes


def to_beats(seconds, grid=GRID):
    return round(seconds * BPM / 60 / grid) * grid


def find_rhythm(notes):
    """Turn note times into a list of (name, beats), including rests."""
    min_rest = MIN_REST * 60 / BPM
    gaps = [b[1] - a[2] for a, b in zip(notes, notes[1:])]
    # the usual small silence between notes, used when there is no next note to measure to
    small_gaps = [gap for gap in gaps if gap < min_rest]
    usual_gap = float(np.median(small_gaps)) if small_gaps else 0

    rhythm = []
    for n, (name, start, end) in enumerate(notes):
        last = n == len(notes) - 1
        if not last and gaps[n] < min_rest:
            rhythm.append((name, max(GRID, to_beats(notes[n + 1][1] - start))))
            continue

        # measured to where the sound fades, which is less exact than the start of
        # the next note, so long notes are rounded to the nearest half beat
        length = end + usual_gap - start
        beats = max(GRID, to_beats(length))
        if beats >= 1:
            beats = to_beats(length, 0.5)
        rhythm.append((name, beats))
        if not last:
            rest = to_beats(notes[n + 1][1] - start) - beats
            if rest > 0:
                rhythm.append(("rest", rest))
    return rhythm


if __name__ == "__main__":
    audio, sr = librosa.load("scale.wav")
    for name, beats in find_rhythm(find_notes(audio, sr)):
        print(name, beats)
