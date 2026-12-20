# Second round of review fixes on the server side (2026-12-14), after measuring:
#  * Piper Alan already leaves 0.59 s between two sentences of one piece at sentence_silence 0.12 (0.70 s at 0.25), so
#    the builder's 0.12 is restored;
#  * Kokoro made two short sentences in one go with 0.04 s between them, so sentences are now made one at a time and a
#    gap is put between them;
#  * a connection dropped by the page while the server reads or writes is not an error worth a traceback.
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
    ('''    "speech": {"length_scale": 1.0, "sentence_silence": 0.25},      # between sentences inside one piece: the same as between two pieces''',
     '''    "speech": {"length_scale": 1.0, "sentence_silence": 0.12},      # Piper: measured 0.59 s between two sentences of one piece (Alan); 0.25 gave 0.70 s'''),
    ('''    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)''',
     '''    srv = QuietServer(("127.0.0.1", PORT), Handler)'''),
    ('''def main():
    global IDLE_RELEASE_S''',
     '''class QuietServer(ThreadingHTTPServer):
    """A window that drops a request (it aborts its /speak requests on every interruption) is not worth a traceback."""
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], ConnectionError):
            return
        super().handle_error(request, client_address)


def main():
    global IDLE_RELEASE_S'''),
])

patch(r"D:\LUKE\interface\luke_voice.py", [
    ('''        if s and out and len(out[-1]) + len(s) < 120:
            out[-1] += " " + s''',
     '''        if s and out and len(out[-1]) + len(s) < 120 and not _ENDS.search(out[-1]):   # a finished sentence stays on its own, so a pause can follow it
            out[-1] += " " + s'''),
    ('''def _sentences(text, limit=280):''',
     '''_ENDS = re.compile(r"[.!?…][\\"')\\]”’]*$")


def _sentences(text, limit=280):'''),
    ('''    """Sentences, joined while short and cut at a comma or a space when one alone is too long for the model (510 sounds)."""''',
     '''    """Sentences, one at a time (clauses after ; or : are joined while short), cut at a comma or a space when one alone
    is too long for the model (510 sounds)."""'''),
    ('''                    if parts:                                 # sentences of one piece: about the same gap as between two pieces
                        parts.append(np.zeros(int(sr * SENTENCE_GAP), dtype=np.float32))
                    parts.append(x)''',
     '''                    if parts and ended:                       # after a finished sentence: about the same gap as between two pieces
                        parts.append(np.zeros(int(sr * SENTENCE_GAP), dtype=np.float32))
                    parts.append(x)
                    ended = bool(_ENDS.search(sent))'''),
    ('''        parts, sr = [], 24000''', '''        parts, sr, ended = [], 24000, False'''),
    ('''# Quiet added between two sentences made for one piece. Each sentence already ends in about 0.1 s of its own quiet and
# starts with about 0.05 s (measured when the server's trimming was added), so 0.10 s more gives roughly the 0.25 s that
# separates two pieces. Worked out from those figures; nobody has listened to it.
SENTENCE_GAP = 0.10''',
     '''# Quiet added between two sentences of one piece. Made together, "Done. Anything else?" had 0.04 s between the sentences
# (measured through /speak), where two pieces are about 0.3 s apart. Each sentence is now made on its own; it carries
# some quiet of its own at each end, and this is added to it. Measured, not listened to.
SENTENCE_GAP = 0.10'''),
])
