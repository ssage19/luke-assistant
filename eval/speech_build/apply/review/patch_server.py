# Review fixes to luke_server.py, luke_stt.py, luke_voice.py (2026-12-14). Each replacement must match exactly once.
import io
import sys


def patch(P, reps):
    s = io.open(P, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    s = s.replace("\r\n", "\n")
    for old, new in reps:
        if s.count(old) != 1:
            sys.exit("%s: expected one match, found %d for:\n%s" % (P, s.count(old), old[:200]))
        s = s.replace(old, new)
    io.open(P, "w", encoding="utf-8", newline="").write(s.replace("\n", nl))
    print(P, len(reps), "replacements")


patch(r"D:\LUKE\interface\luke_server.py", [
    ('''    "speech": {"length_scale": 1.0, "sentence_silence": 0.12},''',
     '''    "speech": {"length_scale": 1.0, "sentence_silence": 0.25},      # between sentences inside one piece: the same as between two pieces'''),
    ('''def _trim_wav(data, clause, lead=0.02):
    """Start at the first sound; end with a pause that fits how the piece ends (a clause: 0.06 s, a sentence: 0.25 s).''',
     '''def _pause_for(text):
    """Which pause follows this piece, from how it ends: a comma is a breath, a colon a beat, a question leaves room."""
    last = text.rstrip().rstrip("\\"'”’)]*_ ")[-1:]
    return "clause" if last and last in ",;—–-" else "colon" if last == ":" else "question" if last == "?" else "sentence"


def _trim_wav(data, clause, lead=0.02):
    """Start at the first sound; end with a pause that fits how the piece ends (`clause` is a key of SPEECH_PAUSE, or
    True/False as before: a clause 0.06 s, a colon 0.18 s, a sentence 0.25 s, a question 0.35 s).'''),
    ('''        y = np.concatenate([x[a:b], np.zeros(int(sr * (SPEECH_PAUSE["clause"] if clause else SPEECH_PAUSE["sentence"])), dtype=np.int16)])''',
     '''        pause = SPEECH_PAUSE.get(clause if isinstance(clause, str) else ("clause" if clause else "sentence"), SPEECH_PAUSE["sentence"])
        y = np.concatenate([x[a:b], np.zeros(int(sr * pause), dtype=np.int16)])'''),
    ('''SPEECH_PAUSE = {"clause": 0.06, "sentence": 0.25}      # seconds of quiet after a piece that ends mid-sentence / at a sentence end''',
     '''# seconds of quiet after a piece, by how it ends: mid-sentence, at a colon before a list, at a sentence end, after a question
SPEECH_PAUSE = {"clause": 0.06, "colon": 0.18, "sentence": 0.25, "question": 0.35}
SPEECH_LEAD = {"first": 0.08, "next": 0.02}            # quiet kept before the first sound: a little more for the first piece of a reply'''),
    ('''def synth_wav(text, voice, rate=None, alive=None, said=None):
    """-> WAV bytes, or b"" when the request was abandoned (`alive()` is False) or there is nothing to say.
    `said`: the text already turned into words by say_text(), when the caller has it."""
    clause = text.rstrip()[-1:] in ",;:—–-"                        # the piece stops mid-sentence: only a breath after it''',
     '''def synth_wav(text, voice, rate=None, alive=None, said=None, first=False):
    """-> WAV bytes, or b"" when the request was abandoned (`alive()` is False) or there is nothing to say.
    `said`: the text already turned into words by say_text(), when the caller has it.
    `first`: the first piece of a reply, which keeps a slightly longer lead-in (an output that has been silent may
    take a moment to open)."""
    clause = _pause_for(text)
    lead = SPEECH_LEAD["first" if first else "next"]'''),
    ('''            return _trim_wav(data, clause) if data else b""''', '''            return _trim_wav(data, clause, lead) if data else b""'''),
    ('''    return _trim_wav(buf.getvalue(), clause)''', '''    return _trim_wav(buf.getvalue(), clause, lead)'''),
    ('''            audio = synth_wav(text, voice, rate, alive, said)
            if not audio:''', '''            audio = synth_wav(text, voice, rate, alive, said, first=data.get("first") is True)
            if not audio:'''),
    ('''        except Exception as e:  # noqa: BLE001
            self._send(500, f"tts error: {e}".encode(), "text/plain")''',
     '''        except ConnectionError:
            return                       # the page dropped this request (an interruption, a new turn): nobody is there to answer
        except Exception as e:  # noqa: BLE001
            try:
                self._send(500, f"tts error: {e}".encode(), "text/plain")
            except ConnectionError:
                pass'''),
])

patch(r"D:\LUKE\interface\luke_stt.py", [
    ('''_REPEAT = re.compile(r"^\\W*((?:hey\\W+)?luke)(?:\\W+luke)+\\b", re.I)''',
     '''_REPEAT = re.compile(r"^\\W*((?:hey\\W+)?luke)(?:\\W+luke(?![\\w'’\\-]))+", re.I)     # not "Luke, Luke's server": a second Luke with 's or a hyphen is a word of the sentence'''),
])

patch(r"D:\LUKE\interface\luke_voice.py", [
    ('''                    if not len(x):
                        raise RuntimeError("no sound came back for: " + sent[:60])
                    parts.append(x)''',
     '''                    if not len(x):
                        raise RuntimeError("no sound came back for: " + sent[:60])
                    if parts:                                 # sentences of one piece: about the same gap as between two pieces
                        parts.append(np.zeros(int(sr * SENTENCE_GAP), dtype=np.float32))
                    parts.append(x)'''),
    ('''def samples(text, voice, speed=1.0, alive=None):''',
     '''# Quiet added between two sentences made for one piece. Each sentence already ends in about 0.1 s of its own quiet and
# starts with about 0.05 s (measured when the server's trimming was added), so 0.10 s more gives roughly the 0.25 s that
# separates two pieces. Worked out from those figures; nobody has listened to it.
SENTENCE_GAP = 0.10


def samples(text, voice, speed=1.0, alive=None):'''),
])
