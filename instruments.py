# name: (semitones from the sound you hear up to the note you read, clef)
# A clef of None means "pick whichever fits the notes best".
INSTRUMENTS = {
    "C instruments": {
        "Concert pitch / piano": (0, None),
        "Flute": (0, "treble"),
        "Oboe": (0, "treble"),
        "Violin": (0, "treble"),
        "Viola": (0, "alto"),
        "Cello": (0, "bass"),
        "Bassoon": (0, "bass"),
        "Trombone": (0, "bass"),
        "Tuba": (0, "bass"),
        "Guitar": (12, "treble"),
        "Double bass / bass guitar": (12, "bass"),
    },
    "B♭ instruments": {
        "Trumpet": (2, "treble"),
        "Clarinet": (2, "treble"),
        "Soprano sax": (2, "treble"),
        "Tenor sax": (14, "treble"),
        "Bass clarinet": (14, "treble"),
    },
    "E♭ instruments": {
        "Alto sax": (9, "treble"),
        "Baritone sax": (21, "treble"),
        "E♭ clarinet": (-3, "treble"),
    },
    "F instruments": {
        "French horn": (7, "treble"),
        "English horn": (7, "treble"),
    },
}


def find_instrument(name):
    """Return (semitones, clef) for an instrument, or None if it isn't in the list."""
    for group in INSTRUMENTS.values():
        if name in group:
            return group[name]
    return None
