"""The PC page with every request answered by stand-ins, for t_page_rest.py and the zoom suite's layout checks. The
stand-ins of eval/polish131_build/shoot131.py (made-up names, nothing reaches a running Luke: the page is opened on a
port nobody listens on) with a set of routes a test can change: OVER (path -> answer, or a function of the body),
POSTS (every POST, in order), PREFS (the server's switches), and G in the page: a pretend microphone and browser
speech service that only count what is asked of them.
"""
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "eval" / "polish131_build"), str(ROOT / "tests")]
import shoot131 as S  # noqa: E402
from page_file import WORKLET_FALLBACK  # noqa: E402

UI = S.UI
BASE = S.BASE
PREF_DEF = {"channelEnter": False, "ruleOffers": True, "provider": "claude_code", "learn": True, "quiet_on": True,
            "quiet_from": "22:00", "quiet_to": "07:00", "speak_reminders": True, "brief_morning": "", "brief_evening": "",
            "wake_for_schedule": False, "connect_mode": "auto", "connect_local_tools": False, "workbench_root": "",
            "project_roots": []}


def setup_state(provider="claude_code", **k):
    st = {"done": True, "provider": provider, "steps": {}, "hardware": {"os": "Windows 11", "ram_gb": 32, "gpu": {"name": "Stand-in GPU", "vram_gb": 12}},
          "claude_code": {"installed": True, "signed_in": True, "plan": "max"}, "anthropic_api": {"key_set": False},
          "huggingface": {"token_set": False, "user": ""},
          "providers": {
              "openai_api": {"offered": True, "key_set": True, "models": [{"id": "gpt-standin-1", "name": "GPT stand-in 1"}], "model": "gpt-standin-1"},
              "openai_codex": {"offered": False}, "gemini_api": {"offered": True, "key_set": False}, "gemini_cli": {"offered": False},
              "openai_compatible": {"offered": True, "key_set": False, "connected": False, "base_url": "", "models": [], "presets": [
                  {"id": "openrouter", "base_url": "https://openrouter.ai/api/v1", "needs_key": True, "key_url": "https://openrouter.ai/settings/keys"},
                  {"id": "ollama", "base_url": "http://127.0.0.1:11434/v1", "running": True},
                  {"id": "lmstudio", "base_url": "http://127.0.0.1:1234/v1", "running": False}]}},
          "local": {"server": {"installed": False, "build": ""}, "models": [], "recommended": [
              {"id": "small-7b", "repo": "standin/small-7b-GGUF", "file": "small-7b-Q4_K_M.gguf", "size_gb": 4.4, "min_vram_gb": 6, "note": "quick replies"}]}}
    st.update(k)
    return st


class Web:
    """One set of stand-ins: over, posts, prefs, config changes."""

    def __init__(self, over=None, prefs=None, config=None, mode="claude"):
        self.over, self.posts, self.prefs = dict(over or {}), [], dict(PREF_DEF, **(prefs or {}))
        self.config, self.mode, self.refuse = dict(config or {}), mode, set()

    def route(self, rt):
        u = urlparse(rt.request.url)
        if f"{u.scheme}://{u.netloc}" != BASE:
            return S.standin(rt)
        path, body = u.path, {}
        if rt.request.method == "POST":
            try:
                body = rt.request.post_data_json or {}
            except Exception:  # noqa: BLE001
                body = {}
            self.posts.append((path, body))
        if path in self.over:
            a = self.over[path]
            a = a(body) if callable(a) else a
            if isinstance(a, tuple):
                return S.js(rt, a[1], a[0])
            return S.js(rt, a)
        if path == "/brain/prefs":
            if rt.request.method == "POST":
                k = body.get("key")
                if k in self.refuse:
                    return S.js(rt, {"ok": False, "error": "not taken"})
                if k in self.prefs and not body.get("check"):
                    self.prefs[k] = body.get("value")
            return S.js(rt, {"ok": True, "prefs": self.prefs, "loosens": {}, "applies": {k: True for k in self.prefs}, "choices": {}})
        if path == "/config":
            c = dict(S.make_demo.config(), profile={"file": "x.md", "text": "PROFILE-TEXT Robin likes tea.", "address": "Robin"})
            c["mode"] = self.mode
            c.update(self.config)
            return S.js(rt, c)
        if path == "/stats":
            s = S.make_demo.stats()
            s.update(today={"seq": 1, "brief_due": 0}, phone={"paired": 0, "seq": 0, "up": True, "handoff": 0})
            m = dict(s.get("model") or {})
            m.update(mode=self.mode, status="ready", error="")
            if self.mode != "claude":
                m.update(name="Stand-in model", label="STAND-IN", alias="stand-in")
            s["model"] = m
            return S.js(rt, s)
        return S.standin(rt)


INIT = """
try{ delete window.BroadcastChannel; }catch(e){}
window.G = Object.assign({sr:0, gum:0, err:'', srErr:'', worklet:true}, %G%);
window.open = () => null;
(() => { const md = navigator.mediaDevices; if(!md) return; const base = md.getUserMedia.bind(md);
  md.getUserMedia = c => { G.gum++; if(G.err){ return Promise.reject(new DOMException(G.msg || 'no', G.err)); } return base(c); };
  class SR { start(){ G.sr++; if(this.onstart) this.onstart(); if(G.srErr) setTimeout(()=>{ this.onerror&&this.onerror({error:G.srErr}); this.onend&&this.onend(); },20); } stop(){} abort(){} }
  window.SpeechRecognition = window.webkitSpeechRecognition = SR;
  if(window.AudioWorklet){ const add=AudioWorklet.prototype.addModule; AudioWorklet.prototype.addModule=function(...a){ if(!G.worklet) return Promise.reject(new DOMException('The user aborted a request.','AbortError')); return add.apply(this,a); }; } })();
if(!localStorage.getItem('kit')){ localStorage.setItem('kit','1');
  localStorage.setItem('luke.settings', JSON.stringify(Object.assign({voiceOn:false, micOn:false, barge:true, watch:false, askSend:false, takeCharge:false, brain:true, appearance:'dark', v:4}, %SET%)));
  localStorage.setItem('luke.lastBrief', String(Date.now())); localStorage.setItem('luke.onboarded','1'); localStorage.setItem('luke.takeCharge','2'); }
"""


def launch(pw):
    return pw.chromium.launch(channel="msedge", headless=True,
                              args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])


def open_page(b, web, w=1440, h=900, settings=None, g=None, wait=True):
    ctx = b.new_context(viewport={"width": w, "height": h}, service_workers="block", permissions=["microphone"], color_scheme="dark")
    src = (UI / "cap-worklet.js").read_text(encoding="utf-8")
    ctx.add_init_script(WORKLET_FALLBACK % (json.dumps("/cap-worklet.js"), json.dumps(src)))
    ctx.add_init_script(INIT.replace("%G%", json.dumps(g or {})).replace("%SET%", json.dumps(settings or {})))
    ctx.route("**/*", web.route)
    ctx.route_web_socket(re.compile(".*"), S.ws_route)
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    page.goto(BASE + "/", wait_until="load")
    if wait:
        page.wait_for_function("() => typeof CFG!=='undefined' && CFG && !!document.getElementById('t-takecharge')", timeout=40000)
        page.wait_for_timeout(900)
    return ctx, page, errs


def text(page, sel):
    return page.evaluate("s => { const e=document.querySelector(s); return e?e.textContent:''; }", sel)


def shown(page, sel):
    return page.evaluate("s => { const e=document.querySelector(s); return !!e && e.getClientRects().length>0 && getComputedStyle(e).visibility!=='hidden'; }", sel)
