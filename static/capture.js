// Runs on the browser's audio thread and passes raw microphone samples to the page.
class Capture extends AudioWorkletProcessor {
  process([channels]) {
    if (channels.length) {
      // mix all microphone channels into one
      const mixed = channels[0].map((_, i) => channels.reduce((sum, c) => sum + c[i], 0) / channels.length);
      this.port.postMessage(mixed);
    }
    return true;
  }
}
registerProcessor("capture", Capture);
