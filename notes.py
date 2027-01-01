"""Find the notes in a recording: what was played, and when."""
import librosa
import numpy as np

VOLUME = 0.15  # ignore anything quieter than 15% of the loudest moment
CONFIDENCE = 0.2  # how sure the pitch detector must be that a note is a real note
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
