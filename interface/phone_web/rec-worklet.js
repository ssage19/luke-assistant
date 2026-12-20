/* LUKE web phone app: hands each block of the microphone to the page while the talk button is held. */
class LukeRec extends AudioWorkletProcessor {
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch && ch.length) this.port.postMessage(ch.slice(0));
    return true;
  }
}
registerProcessor('luke-rec', LukeRec);
