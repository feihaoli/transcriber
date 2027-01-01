// Plays the written score through the speakers and lights up each note as it sounds.
const player = {
  score: null, // the last result from the server
  context: null, // set while playing

  load(score) {
    this.stop();
    this.score = score;
    document.getElementById("play").hidden = !score;
  },

  toggle() {
    if (this.context) this.stop();
    else if (this.score) this.start();
  },

  start() {
    const { sounds, moments, bpm } = this.score;
    const context = new AudioContext();
    const beat = 60 / bpm;
    const begin = context.currentTime + 0.15;
    this.context = context;
    document.getElementById("play").textContent = "■ Stop";

    for (const sound of sounds) {
      this.playNote(context, sound.hz, begin + sound.beat * beat, sound.beats * beat);
    }

    const last = sounds[sounds.length - 1];
    const end = begin + (last.beat + last.beats) * beat + 0.2;
    let next = 0;
    const follow = () => {
      if (this.context !== context) return; // stopped, or started again
      while (next < moments.length && begin + moments[next].beat * beat <= context.currentTime) {
        moments[next].off.forEach((id) => document.getElementById(id)?.classList.remove("playing"));
        moments[next].on.forEach((id) => document.getElementById(id)?.classList.add("playing"));
        next++;
      }
      if (context.currentTime > end) this.stop();
      else this.frame = requestAnimationFrame(follow);
    };
    follow();
  },

  // A soft tone: the note plus two quieter overtones, so low notes carry on small speakers.
  playNote(context, hz, start, length) {
    const volume = context.createGain();
    const release = start + length * 0.92; // a small gap, so repeated notes are heard apart
    volume.gain.setValueAtTime(0, start);
    volume.gain.linearRampToValueAtTime(0.25, start + 0.015);
    volume.gain.setTargetAtTime(0.15, start + 0.015, 0.2);
    volume.gain.setTargetAtTime(0, release - 0.03, 0.015);
    volume.connect(context.destination);
    [1, 0.4, 0.15].forEach((level, i) => {
      const tone = context.createOscillator();
      const overtone = context.createGain();
      tone.frequency.value = hz * (i + 1);
      overtone.gain.value = level;
      tone.connect(overtone).connect(volume);
      tone.start(start);
      tone.stop(start + length);
    });
  },

  stop() {
    cancelAnimationFrame(this.frame);
    this.context?.close();
    this.context = null;
    document.getElementById("play").textContent = "▶ Play";
    document.querySelectorAll("#sheet .playing").forEach((note) => note.classList.remove("playing"));
  },
};

document.getElementById("play").addEventListener("click", () => player.toggle());
