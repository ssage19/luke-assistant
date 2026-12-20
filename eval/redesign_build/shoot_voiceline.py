"""His voice line in the web phone app's top bar (2026-12-18), in each state, both schemes, and with reduced motion:
idle, thinking (the stand-in's reply is held back 4 s), listening (Chrome's fake microphone, the talk button held) and
speaking (a 6 s stand-in voice). Against the stand-in Luke of eval/webapp_build/standin.py; nothing real is touched.

    python shoot_voiceline.py      -> phone_shots/web/bar-<state>-<scheme>[-rm].png
"""
import io
import math
import os
import struct
import sys
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "webapp_build"))
import standin  # noqa: E402

PORT = 18762
P = standin.start(PORT)
fake = sys.modules["luke_claude"]
_reply = fake.reply


def slow(*a, **k):
    time.sleep(4)
    yield from _reply(*a, **k)


def long_voice(*a, **k):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h", int(300 * math.sin(i * 0.05))) for i in range(16000 * 6)))
    return buf.getvalue()


fake.reply = slow
P.SRV.synth_wav = long_voice
from playwright.sync_api import sync_playwright  # noqa: E402

APP = f"http://127.0.0.1:{PORT}/phone/app/"
OUT = os.path.join(HERE, "phone_shots", "web")
os.makedirs(OUT, exist_ok=True)


def until(fn, t=10.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.05)
    return False


with sync_playwright() as pw:
    br = pw.chromium.launch(channel="msedge", headless=True, args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                                                                   "--autoplay-policy=no-user-gesture-required"])
    for scheme, motion in (("light", "no-preference"), ("dark", "no-preference"), ("light", "reduce"), ("dark", "reduce")):
        tag = scheme + ("-rm" if motion == "reduce" else "")
        ctx = br.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2,
                             color_scheme="light", reduced_motion=motion)
        ctx.grant_permissions(["microphone"], origin=f"http://127.0.0.1:{PORT}")
        ctx.add_init_script("try { localStorage.setItem('luke.voice', 'luke'); %s } catch (_) {}"
                            % ("localStorage.setItem('luke.appearance', 'light');" if scheme == "light" else ""))
        page = ctx.new_page()
        page.goto(APP)
        page.fill("#pairCode", standin.make_code(P))
        page.click("#pairBtn")
        page.wait_for_selector("#v-luke:not([hidden])")
        clip = {"x": 0, "y": 0, "width": 390, "height": 84}

        def shot(state):
            page.screenshot(path=os.path.join(OUT, f"bar-{state}-{tag}.png"), clip=clip)
            print(tag, state, repr(page.text_content("#actPlate")), page.get_attribute("#bar", "class"))

        time.sleep(0.6)
        shot("idle")
        page.fill("#sayText", "How is Heron Yard doing?")
        page.click("#sayBtn")
        time.sleep(1.3)
        shot("thinking")
        until(lambda: page.text_content("#actPlate") == "Speaking", 12)
        time.sleep(0.8)
        shot("speaking")
        until(lambda: page.text_content("#actPlate") != "Speaking", 12)
        until(lambda: page.text_content("#talkBtn") == "Hold to Talk", 10)
        box = page.locator("#talkBtn").bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.mouse.down()
        until(lambda: page.text_content("#actPlate") == "Listening", 5)
        time.sleep(1.0)
        shot("listening")
        page.mouse.up()
        time.sleep(0.5)
        ctx.close()
    br.close()
