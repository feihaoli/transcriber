from fractions import Fraction

from music21 import clef, key, metadata, meter, note, pitch, stream, tempo

CLEFS = {"treble": clef.TrebleClef, "alto": clef.AltoClef, "bass": clef.BassClef}


def beats_in_bar(time_signature):
    """Number of quarter-note beats in a bar: "3/4" is 3."""
    top, bottom = time_signature.split("/")
    return Fraction(int(top) * 4, int(bottom))


def written_key(key_name, semitones):
    """Turn a concert key into the key a player reads."""
    concert = key.Key(key_name)
    if semitones % 12 == 0:
        return concert
    # each semitone up is 7 steps around the circle of fifths; stay between
    # 5 flats and 6 sharps so the key is the easier one to read
    sharps = (concert.sharps + 7 * semitones + 5) % 12 - 5
    return key.KeySignature(sharps).asKey(concert.mode)


def write_pitch(name, semitones, signature):
    """Move a note by some semitones, spelled with flats in flat keys and sharps otherwise."""
    written = pitch.Pitch(pitch.Pitch(name).midi + semitones)
    if written.accidental is not None:
        if signature.sharps < 0 and written.accidental.alter > 0:
            written = written.getHigherEnharmonic()
        elif signature.sharps >= 0 and written.accidental.alter < 0:
            written = written.getLowerEnharmonic()
    # use the key's own name for a note where it has one (E sharp in F sharp major)
    if written.name == "F" and "E#" in [p.name for p in signature.pitches]:
        written = written.getLowerEnharmonic()
    # rebuilding from the name drops a hidden natural sign that would be printed
    return pitch.Pitch(written.nameWithOctave)


def make_sheet(rhythm, bpm, time_signature="4/4", key_name="C", title="Transcription",
               semitones=0, clef_name=None):
    """Turn a list of (name, beats) into a music21 score.

    A beat is a quarter note. Use a capital letter for a major key ("G", "B-" for
    B flat major) and a small letter for a minor key ("a"). The key is in
    concert pitch. For instruments that don't read the note they sound, semitones
    is how far to move the notes, and the key signature moves with them.
    """
    part = stream.Part()
    signature = written_key(key_name, semitones)
    part.append([meter.TimeSignature(time_signature), signature])
    part.append(tempo.MetronomeMark(number=bpm))

    for name, beats in rhythm:
        if name == "rest":
            item = note.Rest()
        else:
            item = note.Note(write_pitch(name, semitones, signature))
        item.quarterLength = beats
        part.append(item)

    # fill the last bar with a rest so it isn't left incomplete
    total = sum(beats for _, beats in rhythm)
    missing = -total % beats_in_bar(time_signature)
    # finish the current beat first, so an unfinished triplet is completed properly
    for length in (missing % 1, missing - missing % 1):
        if length:
            part.append(note.Rest(quarterLength=length))

    part.insert(0, CLEFS[clef_name]() if clef_name else clef.bestClef(part))

    # split into bars, tying notes that cross a bar line
    part = part.makeNotation()
    # print each sharp or flat once per bar instead of on every note
    part.makeAccidentals(inPlace=True, overrideStatus=True, cautionaryNotImmediateRepeat=False)
    score = stream.Score([part])
    score.metadata = metadata.Metadata(title=title, composer="")
    return score
