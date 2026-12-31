// The microphone's capture worklet (20-microphone.js openCapture, and the old looks): hands the page 512-sample blocks.
// A file of its own so the page's script-src can stay 'self' plus hashes (luke_csp.py): a blob: URL would need 'blob:'.
class Cap extends AudioWorkletProcessor{constructor(){super();this.b=new Float32Array(512);this.n=0}
  process(i){const c=i[0][0];if(c){for(let k=0;k<c.length;k++){this.b[this.n++]=c[k];if(this.n===512){this.port.postMessage(this.b.slice(0));this.n=0}}}return true}}
registerProcessor('cap',Cap);
