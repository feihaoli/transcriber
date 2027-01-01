"""Work out written note lengths from the times the notes were played.

Each note could be rounded by itself, but then a triplet (0.33 beats) is easily
mistaken for a sixteenth (0.25). Instead, this tries the ways the whole tune could
be written and keeps the one that fits the timing best without being needlessly
complicated.
"""
from fractions import Fraction

import numpy as np

UNIT = 12  # steps per beat: 3 steps = sixteenth, 4 steps = triplet eighth
MIN_REST = 0.5  # silences shorter than this many beats count as part of the note

TIMING = 0.022  # seconds a player is typically early or late
TEMPO_DRIFT = 0.07  # how far from the set tempo they typically are (0.07 = 7%)

# Groups that fill whole beats, in steps, and how unusual each one is.
TRIPLETS = [
    ((4, 4, 4), 1.5),  # eighth-note triplet
    ((8, 4), 2.5),  # swing: long, short
    ((4, 8), 3.5),  # short, long
    ((8, 8, 8), 2.0),  # quarter-note triplet over two beats
]
REPEATED = 0.2  # cost when the tune is already using that group, as in swing
COMMON = {3, 6, 9, 12, 18, 24, 36, 48}  # lengths that are a single plain or dotted note
ODD_LENGTH = 2.0  # cost of any other length
OFF_BEAT = {0: 0, 6: 0.3, 3: 0.8, 9: 0.8}  # cost of the next note starting here in the beat


def misfit(played, steps, bpm):
    """How badly a played length (in beats) matches a written one (in steps)."""
    written = steps / UNIT
    spread = (TIMING * bpm / 60) ** 2 + (TEMPO_DRIFT * written) ** 2
    return (played - written) ** 2 / (2 * spread)


def plain_lengths(played):
    """Written lengths, in steps, close enough to a played length to be worth trying."""
    nearest = round(played * 4)
    reach = 2 + nearest // 4
    return [3 * n for n in range(max(1, nearest - reach), nearest + reach + 1)]


def sounding_steps(held, limit=None):
    """Round how long a note sounded. This is less exact than when the next one starts."""
    steps = max(3, 3 * round(held * 4))
    if steps >= UNIT:
        steps = 6 * round(held * 2)
    return steps if limit is None else min(steps, limit)


def find_rhythm(notes, bpm, beats_per_bar=4):
    """Turn (name, start, end) times in seconds into a list of (name, beats), with rests."""
    if not notes:
        return []
    beat = 60 / bpm
    starts = [start / beat for _, start, _ in notes]
    ends = [end / beat for _, _, end in notes]
    count = len(notes)
    spans = [b - a for a, b in zip(starts, starts[1:])]  # from each note to the next
    gaps = [b - a for a, b in zip(ends, starts[1:])]
    # the usual small silence between notes, used when there is no next note to measure to
    small_gaps = [gap for gap in gaps if gap < MIN_REST]
    usual_gap = float(np.median(small_gaps)) if small_gaps else 0
    held = [end - start + usual_gap for start, end in zip(starts, ends)]
    rest_after = [gap >= MIN_REST for gap in gaps] + [False]
    bar = beats_per_bar * UNIT

    # best[n][place, feel] = (cost, previous state, lengths) for writing the first n
    # notes so that the next one starts at this place in the bar. Feel is the last
    # triplet group used, if any. Lengths are (note, rest).
    best = [{} for _ in range(count + 1)]
    best[0][0, None] = (0, None, [])

    def offer(n, state, cost, before, lengths):
        if state not in best[n] or cost < best[n][state][0]:
            best[n][state] = (cost, before, lengths)

    for n in range(count):
        for state, (cost, _, _) in best[n].items():
            place, feel = state
            # one plain note
            if n == count - 1:
                offer(count, (0, None), cost, state, [(sounding_steps(held[n]), 0)])
            else:
                for steps in plain_lengths(spans[n]):
                    end = (place + steps) % bar
                    price = cost + misfit(spans[n], steps, bpm) + OFF_BEAT[end % UNIT]
                    if rest_after[n]:
                        note = sounding_steps(held[n], limit=steps)
                        lengths = (note, steps - note)
                    else:
                        lengths = (steps, 0)
                        if steps not in COMMON:
                            price += ODD_LENGTH
                    # whole beats don't interrupt a swing feel, but shorter notes do
                    after = feel if steps % UNIT == 0 else None
                    offer(n + 1, (end, after), price, state, [lengths])

            # a whole triplet group, starting on a beat and staying inside the bar
            if place % UNIT:
                continue
            for group, unusual in TRIPLETS:
                last = n + len(group) - 1
                if last >= count or place + sum(group) > bar or any(rest_after[n:last]):
                    continue
                price = cost + (REPEATED if group == feel else unusual) + sum(
                    misfit(spans[n + i], steps, bpm) for i, steps in enumerate(group[:-1])
                )
                lengths = [(steps, 0) for steps in group[:-1]]
                end = (place + sum(group)) % bar
                if last == count - 1:
                    # nothing follows, so only a note held too long counts against it
                    extra = max(0, held[last] - group[-1] / UNIT)
                    price += misfit(group[-1] / UNIT + extra, group[-1], bpm)
                    offer(count, (0, None), price, state, lengths + [(group[-1], 0)])
                elif rest_after[last]:
                    for steps in plain_lengths(max(0.25, spans[last] - group[-1] / UNIT)):
                        after = (end + steps) % bar
                        offer(last + 1, (after, group),
                              price + misfit(spans[last], group[-1] + steps, bpm)
                              + OFF_BEAT[after % UNIT],
                              state, lengths + [(group[-1], steps)])
                else:
                    offer(last + 1, (end, group), price + misfit(spans[last], group[-1], bpm),
                          state, lengths + [(group[-1], 0)])

    # follow the cheapest way back from the end
    n, state = count, (0, None)
    written = []
    while n > 0:
        _, before, lengths = best[n][state]
        written = lengths + written
        n, state = n - len(lengths), before

    rhythm = []
    for (name, _, _), (note, rest) in zip(notes, written):
        rhythm.append((name, Fraction(note, UNIT)))
        if rest:
            rhythm.append(("rest", Fraction(rest, UNIT)))
    return rhythm
