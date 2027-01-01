const $ = (id) => document.getElementById(id);
const maxSeconds = Number(document.querySelector("main").dataset.maxSeconds);

let stopRecording = null; // set while a recording is running
let lastRecording = null; // kept so the music can be redrawn with new settings

function say(message, isError = false) {
  $("status").textContent = message;
  $("status").classList.toggle("error", isError);
}

function playClick(context, time, accented) {
  const tone = context.createOscillator();
  const volume = context.createGain();
  tone.frequency.value = accented ? 1500 : 1000;
  volume.gain.setValueAtTime(0.4, time);
  volume.gain.exponentialRampToValueAtTime(0.001, time + 0.05);
  tone.connect(volume).connect(context.destination);
  tone.start(time);
  tone.stop(time + 0.06);
}

function showBeat(beat) {
  [...$("beats").children].forEach((dot, i) => dot.classList.toggle("on", i === beat));
}

// Counts in one bar, then keeps the beat lights (and optional click) going.
// Clicks are scheduled on the audio clock, which is steadier than setInterval.
function startMetronome(context, bpm, beatsPerBar, keepClicking, onCountedIn) {
  const first = context.currentTime + 0.15;
  let scheduled = 0;
  let shown = -1;
  const timer = setInterval(() => {
    while (first + scheduled * 60 / bpm < context.currentTime + 0.15) {
      if (scheduled < beatsPerBar || keepClicking) {
        playClick(context, first + scheduled * 60 / bpm, scheduled % beatsPerBar === 0);
      }
      scheduled++;
    }
    const now = Math.floor((context.currentTime - first) * bpm / 60);
    if (now > shown && now >= 0) {
      shown = now;
      showBeat(now % beatsPerBar);
      if (now < beatsPerBar) say(`Get ready: ${beatsPerBar - now}`);
    }
  }, 20);
  // start a moment early so a note played right on the beat isn't cut off
  const wait = (first + beatsPerBar * 60 / bpm - context.currentTime - 0.1) * 1000;
  const countIn = setTimeout(onCountedIn, wait);
  return () => {
    clearInterval(timer);
    clearTimeout(countIn);
    showBeat(-1);
  };
}

// Joins the recorded pieces into one WAV file that Python can read.
function toWav(pieces, sampleRate) {
  const samples = new Float32Array(pieces.reduce((total, piece) => total + piece.length, 0));
  let position = 0;
  for (const piece of pieces) {
    samples.set(piece, position);
    position += piece.length;
  }
  if (!samples.length) throw new Error("Nothing was recorded. Try again and play for a little longer.");
  if (!samples.some((s) => Math.abs(s) > 0.001)) {
    throw new Error("The microphone only recorded silence. Check that it isn't muted and that your browser is using the right one.");
  }
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (at, value) => [...value].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)));
  text(0, "RIFF");
  view.setUint32(4, 36 + samples.length * 2, true);
  text(8, "WAVEfmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // uncompressed
  view.setUint16(22, 1, true); // one channel
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, samples.length * 2, true);
  samples.forEach((s, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, s)) * 32767, true));
  return new Blob([view], { type: "audio/wav" });
}

async function transcribe(wav, settings) {
  const form = new FormData();
  form.append("audio", wav, "recording.wav");
  for (const [name, value] of Object.entries(settings)) form.append(name, value);
  const response = await fetch("/transcribe", { method: "POST", body: form });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.error || "Something went wrong while writing the music.");
  return result;
}

function lockSettings(locked) {
  document.querySelectorAll("#settings input, #settings select, #tap").forEach((e) => { e.disabled = locked; });
}

function readSettings() {
  return {
    instrument: $("instrument").value,
    bpm: $("bpm").value,
    time_signature: $("time-signature").value,
    key: $("key").value,
  };
}

async function writeMusic() {
  player.load(null); // the old music is about to be replaced
  say("Writing your sheet music…");
  const settings = readSettings();
  const result = await transcribe(lastRecording, settings);
  $("sheet").innerHTML = result.pages.join("");
  player.load(result);
  say(`Done. Written for: ${settings.instrument}, which reads this in ${result.written_key}.`);
}

// Changing a setting redraws the last recording, so there's no need to play it again.
async function redraw() {
  if (!lastRecording || !$("settings").reportValidity()) return;
  lockSettings(true);
  $("record").disabled = true;
  try {
    await writeMusic();
  } catch (problem) {
    $("sheet").replaceChildren(); // don't leave music that no longer matches the settings
    say(problem.message, true);
  } finally {
    $("record").disabled = false;
    lockSettings(false);
  }
}

const TAP_PAUSE = 2500; // milliseconds without a tap before starting over
let taps = [];
let tapTimer;

function tapTempo(time) {
  if (taps.length && time - taps[taps.length - 1] > TAP_PAUSE) taps = [];
  taps = [...taps, time].slice(-9); // average the last 8 gaps, so it follows a change of speed
  clearTimeout(tapTimer);
  if (taps.length < 2) {
    say("Keep tapping along to the beat.");
  } else {
    const gap = (time - taps[0]) / (taps.length - 1);
    $("bpm").value = Math.min(240, Math.max(30, Math.round(60000 / gap)));
    say(`Tempo: ${$("bpm").value} BPM`);
    tapTimer = setTimeout(redraw, TAP_PAUSE); // once the tapping has stopped
  }
}

async function record() {
  clearTimeout(tapTimer);
  taps = [];
  const settings = readSettings();
  const beatsPerBar = Number(settings.time_signature.split("/")[0]);
  const button = $("record");
  let stream, context, stopMetronome;

  lastRecording = null;
  player.load(null); // so playback isn't picked up by the microphone
  lockSettings(true);
  button.disabled = true;
  $("sheet").replaceChildren();
  $("beats").replaceChildren(...Array.from({ length: beatsPerBar }, () => document.createElement("span")));

  try {
    say("Allow the microphone to start.");
    if (!navigator.mediaDevices) throw new Error("This browser can't record here. The page needs HTTPS or localhost.");
    // these filters are made for speech and damage music
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
    });
    context = new AudioContext();
    await context.resume();

    await context.audioWorklet.addModule("/static/capture.js");

    // raw samples straight from the microphone, so there is nothing to decode
    const pieces = [];
    let recording = false;
    const capture = new AudioWorkletNode(context, "capture");
    capture.port.onmessage = (event) => { if (recording) pieces.push(event.data); };
    context.createMediaStreamSource(stream).connect(capture).connect(context.destination);

    let finish;
    const finished = new Promise((resolve) => { finish = resolve; });

    let limit;
    stopMetronome = startMetronome(context, Number(settings.bpm), beatsPerBar, $("click").checked, () => {
      recording = true;
      say("Recording. Press Stop when you're done.");
      button.textContent = "Stop";
      button.classList.add("recording");
      button.disabled = false;
      stopRecording = () => {
        recording = false;
        finish();
      };
      limit = setTimeout(stopRecording, maxSeconds * 1000);
    });

    await finished;
    clearTimeout(limit);
    stopMetronome();
    stream.getTracks().forEach((track) => track.stop());
    button.disabled = true;

    lastRecording = toWav(pieces, context.sampleRate);
    await writeMusic();
  } catch (problem) {
    const messages = {
      NotAllowedError: "The microphone is blocked. Allow it in your browser and try again.",
      NotFoundError: "No microphone was found.",
    };
    say(messages[problem.name] || problem.message, true);
  } finally {
    stopMetronome?.();
    stream?.getTracks().forEach((track) => track.stop());
    context?.close();
    stopRecording = null;
    button.textContent = "Record";
    button.classList.remove("recording");
    button.disabled = false;
    lockSettings(false);
  }
}

for (const id of ["instrument", "bpm", "time-signature", "key"]) {
  $(id).addEventListener("change", redraw);
}

// pointerdown is the moment of the tap; click with no detail is the keyboard
$("tap").addEventListener("pointerdown", (event) => tapTempo(event.timeStamp));
$("tap").addEventListener("click", (event) => { if (event.detail === 0) tapTempo(event.timeStamp); });

$("settings").addEventListener("submit", (event) => {
  event.preventDefault();
  if (stopRecording) stopRecording();
  else record();
});
