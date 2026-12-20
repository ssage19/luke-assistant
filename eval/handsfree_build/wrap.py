import sys
src = open(sys.argv[1], encoding='utf-8').read()
fn = src[src.index('async () => {'):].rstrip()
fn = fn.replace("const saveAsk = S.askSend;", "const saveAsk = S.askSend, realPickup = window.watchPickup; window.watchPickup = async () => {};")
fn = fn.replace("S.askSend = saveAsk; saveSettings();", "window.watchPickup = realPickup; S.askSend = saveAsk; saveSettings();")
open(sys.argv[2], 'w', encoding='utf-8').write("async (page) => {\n  const res = await page.evaluate(" + fn + ");\n  return res.join(String.fromCharCode(10));\n}\n")
