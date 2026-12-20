// ---------- asleep and awake ----------
// "Luke, go to sleep": he says so, his own window closes, the model is released, and his server goes back to
// listening for "Luke, wake up". If he is in an ordinary browser tab the tab is left open and shows the asleep screen.
const SLEEP_RE=/^(?:please\s+)?(?:(?:go|goes|going|gone|got)(?: back)? to sleep|go to standby|sleep now|time to sleep|you can (?:go (?:back )?to )?sleep(?: now)?|good ?night(?:,? luke)?)[\s.!]*$/i;
async function goToSleep(text, quiet){ const byVoice=wakeInfo&&wakeInfo.on&&wakeInfo.available;
  if(!quiet) localReply(text,pick(['Going to sleep.','Resting now, '+sir()+'.','Standing down.','Good night, '+sir()+'.']));
  for(let i=0;i<60 && (speaking||ttsBusy);i++) await new Promise(r=>setTimeout(r,250));   // let him finish saying it
  tuneClose(); ttsReset(); holdAbort(); micStop(); asleepPage=true; $('sleepHint').textContent=byVoice?'He wakes by voice, or with the button below.':'Press Ctrl + Alt + L, or click below'; $('asleep').classList.add('show'); setState('ASLEEP','off');
  try{ await fetch('/sleep',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}); }catch(e){} }
// His server heard "Luke, wake up" (or you clicked): come back.
function wakePage(quiet){ const was=asleepPage; asleepPage=false; $('asleep').classList.remove('show'); if(was) boardSoon(800);
  if(standby) return; setState(modelUp?'ONLINE':'LOADING MODEL', 'on'); if(S.micOn && !micActive) micStart(); if(was) warmVoice(true);
  if(quiet!==true && (was||document.hidden)) localReply('',pick([`I’m here, ${sir()}.`,'Here.','Ready.','Go ahead.',`Back with you, ${sir()}.`])); }

