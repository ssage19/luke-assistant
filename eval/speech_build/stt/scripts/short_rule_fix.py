"""The proposed change to the "too short to be an order" rule, measured: an order said over Luke is kept, however
short, when the transcript starts with his name or is one of the short replies the page already knows.
Also the risk side: do short noises come out of the recogniser as something starting with "Luke"?"""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import capture_sim as C
from common import RATE, ROOT, _rng, room_noise
from vadport import BLOCK

# the page's own patterns (ui/index.html), ported
SEND_YES = re.compile(r"^(?=.*\b(?:yes|yeah|yep|yup|ok|okay|sure|send|go ahead|do it|confirm|confirmed)\b)(?:(?:yes|yeah|yep|yup|ok(?:ay)?|sure|please|send(?: it| that)?(?: now| on| over)?|go ahead|do it|confirm(?:ed)?|luke|thanks|thank you)[\s,.!]*){1,4}$", re.I)
CANCEL_RE = re.compile(r"^(?:(?:ok(?:ay)?|yeah|yes|oh|um+|uh+|actually|well|sorry)[\s,.!]+)*(?:no|nope|not now|not yet|don[’']?t|do not|never ?mind|cancel|leave it|wait|hold on|hang on|stop|scrap (?:it|that)|forget (?:it|that))\b", re.I)
SLEEP_RE = re.compile(r"^(?:please\s+)?(?:(?:go|goes|going|gone|got)(?: back)? to sleep|go to standby|sleep now|time to sleep|you can (?:go (?:back )?to )?sleep(?: now)?|good ?night(?:,? luke)?)[\s.!]*$", re.I)
STOP_RE = re.compile(r"^(?:ok(?:ay)?[\s,.]+|please[\s,]+)?(?:stop|stop it|stop talking|quiet|be quiet|enough|that'?s enough|that'?s all|cancel|never ?mind|silence|hush|shh+|shush|shut up|thank you|thanks)(?:[\s,]+(?:please|luke|thanks|thank you))?[\s.!]*$", re.I)


def after_name(t):
    w = t.strip().split()
    c = lambda x: re.sub(r"[^a-z]", "", (x or "").lower())      # noqa: E731
    start = 1 if w and c(w[0]) == "luke" else (2 if len(w) > 1 and c(w[0]) == "hey" and c(w[1]) == "luke" else -1)
    return None if start < 0 else re.sub(r"^[\s,.:!?]+", "", " ".join(w[start:])).strip()


res = {}
ROWS = [r for r in C.ROWS if r["kind"] in ("cmd", "follow") and r["say"] != "Luke, wake up."]
for name, kw in {"normal 0.03, quiet room": dict(level=0.03, noise_rms=0.002), "normal 0.03, fan 0.006": dict(level=0.03, noise="fan", noise_rms=0.006)}.items():
    now = new = n = 0
    for r in ROWS:
        x, s0, s1 = C.stream(r, **kw)
        kept = [u for u in C.run_page(x, speaking=lambda b, v: True) if u["kept"] and u["last"] * BLOCK > s0 - RATE]
        n += 1
        if not kept:
            now += 1; new += 1
            continue
        u = kept[0]
        text = C.REC(x[u["first"] * BLOCK:(u["last"] + 1) * BLOCK])
        said = after_name(text)
        body = (said if said is not None else text).strip()
        if STOP_RE.match(body):
            continue                                              # handled by words already
        short = u["voiced"] < 25
        named = said is not None and len(re.sub(r"[^a-z0-9]", "", body.lower())) >= 2
        known = bool(SLEEP_RE.match(body) or SEND_YES.match(body) or CANCEL_RE.match(body))
        now += short
        new += short and not (named or known)
    res[name] = dict(orders=n, thrown_away_now=now, thrown_away_with_change=new)
    print(f"{name:26s} orders said over his voice: {n}; thrown away now {now} ({100*now/n:.0f}%); with the change {new} ({100*new/n:.0f}%)", flush=True)

# the risk: short sounds that are not speech, as the recogniser writes them
rng = _rng("bursts")
outs = []
for k in range(60):
    n = int(rng.uniform(0.25, 0.8) * RATE)
    kind = k % 4
    t = np.arange(n) / RATE
    if kind == 0:
        b = rng.normal(0, 1, n) * np.exp(-t / 0.08)                       # clap, knock
    elif kind == 1:
        b = np.sin(2 * np.pi * rng.uniform(80, 200) * t) * np.exp(-t / 0.15)   # thud
    elif kind == 2:
        b = rng.normal(0, 1, n) * np.hanning(n)                           # breath, cough-like hiss
    else:
        f = rng.uniform(300, 900)
        b = (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(4 * np.pi * f * t)) * np.hanning(n)   # beep, hum
    b = b / (np.sqrt(np.mean(b ** 2)) + 1e-9) * rng.uniform(0.03, 0.15)
    x = room_noise(n + int(1.3 * RATE), rng) * 0.002
    x[int(0.3 * RATE):int(0.3 * RATE) + n] += b
    outs.append(C.REC(x.astype(np.float32)))
named = [t for t in outs if after_name(t) is not None and len(re.sub(r"[^a-z0-9]", "", after_name(t).lower())) >= 2]
known = [t for t in outs if SLEEP_RE.match(t) or SEND_YES.match(t) or CANCEL_RE.match(t)]
some = [t for t in outs if t]
res["noise_bursts"] = dict(n=len(outs), any_text=len(some), start_with_luke_plus_words=len(named), read_as_a_known_reply=len(known), samples=sorted(set(some))[:20])
print(f"60 short noises (0.25-0.8 s) through today's recogniser: any text {len(some)}, 'Luke' plus words {len(named)}, a known reply {len(known)}; examples: {sorted(set(some))[:12]}")
(ROOT / "results" / "short_rule_fix.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
