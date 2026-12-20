# Brings the builder's t_page_logic.js (copied here) in line with the review fixes: what changed on purpose is restated.
import io
import sys
P = r"D:\LUKE\eval\speech_build\apply\review\t_page_logic.js"
s = io.open(P, encoding="utf-8", newline="").read()
for old, new in [
    (r"const names = [/^const squash=/, /^function forSpeech\(/,", r"const names = [/^const squash=/, /^function listMark\(/, /^function forSpeech\(/, /^const ENDS_ASKING=/, /^const askedNow=/,"),
    ("ok('go to sleep without the name', ord('Go to sleep.'));", "ok('go to sleep without the name is not carried out over him', !ord('Go to sleep.'));"),
    ("ok('brief me without the name', ord('Brief me.'));", "ok('brief me without the name is not carried out over him', !ord('Brief me.'));"),
    ("ok('send it with a message open', ord('Send it.'));", "ok('send it with a message open needs his name over him', !ord('Send it.'));\nok('Luke, send it with a message open', ord('Luke, send it.'));"),
    ("ok('yes with a message open', ord('Yes.'));", "ok('yes with a message open needs his name over him', !ord('Yes.'));\nok('Luke, yes with a message open', ord('Luke, yes.'));"),
    ("ok('go ahead with a start open', ord('Go ahead.'));", "ok('go ahead with a start open needs his name over him', !ord('Go ahead.'));"),
    ("ok('yes with a folder question open', ord('Yes.'));", "ok('yes with a folder question open needs his name over him', !ord('Yes.'));\nok('no with a folder question open', ord('No.'));"),
    ("""'Ooh.', "I'm sorry.", 'Mm-hmm.'""", """'Ooh.', 'Mm-hmm.'"""),
    ("""'What?', 'Okay.']) ok('not noise""", """'What?', 'Okay.', 'Sorry?', "I'm sorry."]) ok('not noise"""),
]:
    if s.count(old) != 1:
        sys.exit("no single match for: " + old)
    s = s.replace(old, new)
io.open(P, "w", encoding="utf-8", newline="").write(s)
print("ok")
