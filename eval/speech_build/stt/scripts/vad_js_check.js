// Runs the page's own vadFeed (cut out of ui/index.html, unchanged) on a raw float32 file, to check the Python port.
// usage: node vad_js_check.js <index.html> <audio.f32> [speaking 0|1]
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const a = html.indexOf('const VAD={'), b = html.indexOf('function wavFrom');
if (a < 0 || b < 0) throw new Error('vadFeed not found');
const code = html.slice(a, b);
const raw = fs.readFileSync(process.argv[3]);
const x = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4);
const spk = process.argv[4] === '1';
const out = [];
const run = new Function('x', 'out', 'spk', `
  let speaking=spk, ttsBusy=false, ttsHeld=false, busy=false, talkUntil=0, n=0;
  const $=()=>({textContent:''}), updateMic=()=>{}, ttsRelease=()=>{}, ttsHold=()=>{ ttsHeld=true; };
  const transcribeUtterance=(utt,barge,voiced)=>{ out.push({len:utt.length, voiced, barge, sent_at:n}); };
  ${code}
  for(let i=0;i+512<=x.length;i+=512){ vadFeed(x.subarray(i,i+512)); n++; }
  return sttQueue;`);
run(x, out, spk).then(() => console.log(JSON.stringify(out)));
