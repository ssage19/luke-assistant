// Runs the page's own vadFeed (cut out of ui/index.html, unchanged) on a raw float32 file and prints every utterance.
// usage: node t_cutter.js <index.html> <audio.f32> <settings json> <speaking 0|1>
// Between blocks the event loop is given a turn, as in the page (blocks arrive 32 ms apart), so an utterance that ended
// is handed on before the next block. "He is paused" (ttsHeld) ends when the utterance is handed on or dropped.
const fs = require('fs');
const html = fs.readFileSync(process.argv[2], 'utf8');
const a = html.indexOf('const TUNE_OK='), b = html.indexOf('function wavFrom');
if (a < 0 || b < 0 || b < a) throw new Error('vadFeed not found');
const code = html.slice(a, b);
const raw = fs.readFileSync(process.argv[3]);
const x = new Float32Array(raw.buffer, raw.byteOffset, raw.length / 4);
const S = JSON.parse(process.argv[4]);
const spk = process.argv[5] === '1';
const run2 = new Function('x', 'S', 'spk', `
  let speaking=spk, ttsBusy=false, ttsHeld=false, busy=false, talkUntil=0, n=0; const out=[];
  const $=()=>({textContent:''}), updateMic=()=>{}, ttsRelease=()=>{ ttsHeld=false; }, ttsHold=()=>{ ttsHeld=true; };
  const transcribeUtterance=(utt,barge,voiced)=>{ ttsHeld=false; out.push({len:utt.length, voiced, barge:!!barge, sent_at:sentAt}); };
  let sentAt=0;
  ${code}
  return (async()=>{ for(let i=0;i+512<=x.length;i+=512){ const had=!!(vad&&vad.utt); vadFeed(x.subarray(i,i+512)); if(had && !vad.utt) sentAt=n;
      n++; await new Promise(r=>setImmediate(r)); }
    await sttQueue; return out; })();`);
run2(x, S, spk).then(out => console.log(JSON.stringify(out)));
