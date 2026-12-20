async (page) => {
  await page.mouse.click(700, 500);
  return await page.evaluate(async () => {
    const T = window.__t;
    setVoiceOn(true); setMicOn(true);
    await new Promise(r => setTimeout(r, 1500));
    const d = {};
    d.sleep = await T.clip('sleep', 'Luke, go to sleep.');
    d.brief = await T.clip('brief', 'Luke, brief me.', 'en_US-joe-medium');
    d.tokyo = await T.clip('tokyo', 'Luke, what time is it in Tokyo?', 'en_US-norman-medium');
    d.sendit = await T.clip('sendit', 'Send it.');
    d.lukesend = await T.clip('lukesend', 'Luke, send it.');
    d.other = await T.clip('other', 'Did you remember to put the bins out this morning?', 'en_US-joe-medium');
    d.other2 = await T.clip('other2', 'I think the kettle has just boiled.', 'en_US-norman-medium');
    d.own = await T.clip('own', 'The second thing is that the garden shed build finished without a single warning, which is unusual for that project.', 'en_GB-alan-medium', 0.909);
    d.ownshort = T.make('ownshort', [['own', 1.9, 2.5]]);
    d.thud = T.noise('thud', 0.25, 1);
    d.cough = T.noise('cough', 0.45, 0.6);
    return { d, state: { micActive, micEngine, speaking, voiceOn: S.voiceOn, micOn: S.micOn, endWait: S.endWait, voice: S.voice, SPEECH: !!SPEECH, mode: CFG && CFG.mode, ac: T.ac && T.ac.state, micCtx: micCtx && micCtx.state, heard: $('heard').textContent, calls: T.calls.map(c => c.path + (c.blocked ? ' (blocked)' : '') + (c.mode ? ' ' + c.mode : '')) } };
  });
}
