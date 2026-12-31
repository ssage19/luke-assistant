"""What a Claude Code screen is showing, read from the text of the terminal Luke's session host keeps for it.

classify(lines) -> {"state", "prompt"}:
  state   "prompt"   one of Claude Code's own questions is on screen and waits for a key (permission, folder trust,
                     resume, plan approval, a question from the session)
          "working"  a turn is running ("esc to interrupt" is on screen)
          "input"    the input box is showing and nothing else asks for anything
          "unknown"  anything else (starting, a full-screen view, a screen this module does not recognise)
  prompt  None, or {sure, kind, title, detail, command, cut, question, options: [{n, text, selected}], lines, sig}
          sure is True only when the whole block was read: a numbered list counting up from 1 with exactly one
          selected line, a footer line under it, and nothing after the footer. When sure is False the page says
          "open the tab to answer" and offers no buttons.

Nothing here answers anything: the session host presses a key only when the page asks for an option of a prompt
whose `sig` still matches the screen (host.answer), and the page asks only after the user's click or spoken yes.
"""
import hashlib
import re

OPTION = re.compile(r"^(\s*)([❯›>▶]\s*)?(\d{1,2})[.)]\s+(\S.*)$")
FOOTER = re.compile(r"(?:\besc\b|\benter\b|\btab\b|↑|↓).{0,80}(?:cancel|confirm|select|exit|amend|navigate|go back|skip)", re.I)
# Claude Code draws its own rules from the first column and indents every row of a command (" " or " │ "). So a row of
# hyphens or dashes that belongs to the command is never a rule: taken for one, the card showed "npm test" and Yes ran
# what came after it (seen with Claude Code 2.1.354, tests/screens/2.1.354).
RULE = re.compile(r"^[─━═]{20,}\s*$")
DASHED = re.compile(r"^[╌┄┈╍┅┉-]{20,}\s*$")
WORKING = re.compile(r"\besc to interrupt\b", re.I)
INPUT = re.compile(r"^\s*[❯>]\s?(?!\s*\d{1,2}[.)]\s)")
TIP = re.compile(r"^\s*Tip:", re.I)
BOX = re.compile(r"^[\s│┃╭╮╰╯]*$")
ASK_HEAD = re.compile(r"^\s*(?:←\s*)?[☐☒✔✓□◻■]\s+\S")
COMMAND_MAX = 2000                                           # of a prompt's command; "cut" says when there was more
PLAIN = re.compile(r"^(\s*)(❯\s+|\s{2})(\S.*)$")             # an option line of an unnumbered list
FREE = re.compile(r"^type something\b", re.I)                # the question tool's free-text option
CHAT = re.compile(r"^chat about this\b", re.I)              # ... and its way back to the chat

# What may be typed into a session for someone other than the user at its keyboard (2026-12-19). Control characters
# are taken out (C0 except tab and line end, DEL, C1): an ESC could end the bracketed paste ("\x1b[201~") and turn the
# rest of the text into key presses. A message that begins with "!" (Claude Code's shell mode: the line runs as a
# command) or with "/word" (one of its commands, or a custom one that may run a shell line) is never typed for the
# model, the phone or a chained instruction: the user types those in the session's tab himself.
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]")
COMMAND = re.compile(r"^\s*(?:!|/[A-Za-z][\w:.\-]*(?=\s|$))")


def clean_typed(text):
    """The text with line ends made "\\n" and every other control character removed."""
    return CONTROL.sub("", str(text or "").replace("\r\n", "\n").replace("\r", "\n"))


def command_like(text):
    """Why `text` must not be typed for anyone but the user himself, or "" when it may."""
    m = COMMAND.match(str(text or ""))
    if not m:
        return ""
    word = m.group(0).strip()
    if word == "!":
        return "it begins with “!”, which Claude Code runs as a shell command: type that in its tab yourself"
    return f"it begins with “{word[:30]}”, which Claude Code reads as one of its commands: type that in its tab yourself"


def _strip_box(s):
    """A line of a boxed prompt without its side bars."""
    s = s.rstrip()
    s = re.sub(r"^\s*[│┃]\s?", " ", s)
    s = re.sub(r"\s?[│┃]\s*$", "", s)
    return s


def _kind(title, question):
    t = (title + " " + question).lower()
    if "trust" in t:
        return "trust"
    if "plan" in t:
        return "plan"
    if "resume" in t:
        return "resume"
    if question.lower().startswith(("do you want to", "allow", "proceed")):
        return "permission"
    return "question"


def _sig(parts):
    return hashlib.sha1("\x1f".join(parts).encode("utf-8", "replace")).hexdigest()[:16]


def _prompt(lines):
    """The prompt block at the bottom of the screen, or None."""
    n = len(lines)
    end = n - 1
    while end >= 0 and not lines[end].strip():
        end -= 1
    if end < 2:
        return None
    footer = lines[end].strip()
    has_footer = bool(FOOTER.search(footer)) and not OPTION.match(lines[end])
    last_opt = end - 1 if has_footer else end
    while last_opt >= 0 and not lines[last_opt].strip():
        last_opt -= 1
    # walk up over options and their continuation lines
    i, opts, cont, first_idx = last_opt, [], [], last_opt
    while i >= 0 and i >= last_opt - 60:
        ln = lines[i]
        if not ln.strip():
            if opts and i - 1 >= 0 and (OPTION.match(lines[i - 1] or "") or len(lines[i - 1]) - len(lines[i - 1].lstrip()) >= 3):
                i -= 1                                     # a blank line between two options (descriptions)
                continue
            break
        if opts and RULE.match(ln) and i - 1 >= 0 and lines[i - 1].strip() and \
                (OPTION.match(lines[i - 1]) or len(lines[i - 1]) - len(lines[i - 1].lstrip()) >= 3):
            i -= 1                                         # the rule a question draws above "Chat about this" (2026-12-16)
            continue
        m = OPTION.match(ln)
        if m:
            label = m.group(4).strip()
            desc = " ".join(s.strip() for s in reversed(cont)).strip()
            text = (label + " " + desc).strip() if desc else label
            cont = []
            opts.append({"n": int(m.group(3)), "text": text, "label": label, "desc": desc, "selected": bool(m.group(2)),
                         "col": len(m.group(1)) + len(m.group(2) or "")})
            first_idx = i
            i -= 1
            continue
        indent = len(ln) - len(ln.lstrip())
        if indent >= 3:
            cont.append(ln)                                 # wrapped text or a description under an option
            i -= 1
            continue
        break
    numbered = True
    if len(opts) < 2:
        # An unnumbered list (seen 2026-12-16: the folder-trust question "❯ No, exit / Yes, I trust this folder"): the
        # lines just above the footer, one marked with ❯, the rest indented to the same text column. Answered by moving
        # the ❯ and pressing Enter (the caller sees numbered=False); n counts them from 1 in screen order.
        if not has_footer:
            return None                                     # without Claude Code's footer under it, it is not a prompt
        plain, i = [], last_opt
        while i >= 0 and i >= last_opt - 12:
            m2 = PLAIN.match(lines[i])
            if not lines[i].strip() or RULE.match(lines[i]) or not m2:
                break
            plain.append((i, m2))
            i -= 1
        plain.reverse()
        cols = {len(m.group(1)) + len(m.group(2)) for _, m in plain}
        if len(plain) >= 2 and len(cols) == 1 and sum(1 for _, m in plain if m.group(2).strip()) == 1:
            opts = [{"n": k + 1, "text": m.group(3).strip(), "label": m.group(3).strip(), "desc": "", "selected": bool(m.group(2).strip()),
                     "col": len(m.group(1)) + len(m.group(2))} for k, (_, m) in enumerate(plain)][::-1]
            first_idx, numbered = plain[0][0], False
        else:
            return None
    opts.reverse()
    first_opt_line = first_idx                              # indented lines above the first option are not options
    nums = [o["n"] for o in opts]
    sure = has_footer and nums == list(range(1, len(opts) + 1)) and sum(o["selected"] for o in opts) == 1
    # the question: the nearest line above the options
    j = first_opt_line - 1
    while j >= 0 and not lines[j].strip():
        j -= 1
    question = lines[j].strip() if j >= 0 else ""
    # the body: up to the rule above it (or a gap of two blank lines, or 30 lines; between the two dashed rules lies the
    # command, which may be longer and hold empty rows of its own)
    top, k, blanks, marks = j, j - 1, 0, 0
    while k >= 0 and (j - k <= 30 or marks):
        if RULE.match(lines[k]):
            break
        marks += bool(DASHED.match(lines[k]))
        blanks = blanks + 1 if not lines[k].strip() and marks != 1 else 0
        if blanks >= 2:
            break
        top = k
        k -= 1
    ruled = k >= 0 and RULE.match(lines[k]) is not None
    body = [lines[x] for x in range(top, j) if lines[x].strip() and not DASHED.match(lines[x]) and not BOX.match(lines[x])]
    # the command or path: the lines between the two dashed rules, when there are some
    dashed = [x for x in range(top, j) if DASHED.match(lines[x])]
    command = ""
    if len(dashed) >= 2:
        command = " ".join(lines[x].strip() for x in range(dashed[0] + 1, dashed[1]) if lines[x].strip())
    title = body[0].strip() if body else ""
    detail, in_tip = [], False
    for b in body[1:]:
        t = b.strip()
        if TIP.match(b):
            in_tip = True                                   # a tip, and the lines it wrapped onto (they start in lower case)
            continue
        if in_tip and t[:1].islower() or in_tip and t[:1] in "\"'“":
            continue
        in_tip = False
        if t != command and (not command or t not in command):
            detail.append(t)
    kind = _kind(title, question)
    # A question the session asks with Claude Code's question tool (AskUserQuestion; first seen for real 2026-12-16):
    # a header "☐ <topic>" (with several questions, a row of them and "✔ Submit"), the question as a boxed paragraph,
    # then the options with a description under each, "Type something." and, under a rule, "Chat about this".
    head = None
    for x in range(j, max(-1, j - 30), -1):
        if RULE.match(lines[x]):
            break
        if ASK_HEAD.match(lines[x]):
            head = x
            break
    if head is not None:
        para = [lines[y].strip() for y in range(head + 1, j + 1) if lines[y].strip() and not BOX.match(lines[y])]
        if para:
            # a boxed paragraph wraps: its lines are one sentence; the review of a form lists answers, one a line
            question = ("\n" if para[0].lower().startswith("review your answers") else " ").join(para)
            title = re.sub(r"\s{2,}", "  ", lines[head].strip().lstrip("←").strip()).rstrip("→").strip()
            detail, kind = [], "ask"
            # the form's last screen ("Review your answers … 1. Submit answers 2. Cancel") has no footer line
            if not sure and nums == list(range(1, len(opts) + 1)) and sum(o["selected"] for o in opts) == 1 and \
                    all(not lines[y].strip() for y in range(last_opt + 1, n)):
                sure = True
    if not numbered and head is None:
        # an unnumbered list's question is the whole paragraph above it (the trust screen ends on "Security guide")
        para = [b.strip() for b in body[1:]] + ([question] if question else [])
        question = " ".join(p for p in para if p and p.lower() != "security guide") or question
        low = (title + " " + question + " " + " ".join(o["text"] for o in opts)).lower()
        kind = "trust" if "trust" in low else kind
        detail = []
    if not question or question == title:
        sure = False
    if kind == "permission" and len(dashed) == 1:
        sure = False                                        # where the command starts is off the screen: only part of it was read
    raw = [lines[x].rstrip() for x in range(top, end + 1)]
    clean_opts = [{"n": o["n"], "text": o["text"][:300], "label": o["label"][:200], "desc": o["desc"][:400], "selected": o["selected"],
                   "free": bool(FREE.match(o["label"])), "chat": bool(CHAT.match(o["label"]))} for o in opts]
    sig = _sig([title, command, question] + [f'{o["n"]}.{o["text"]}' for o in clean_opts])
    return {"sure": bool(sure), "kind": kind, "title": title[:200], "detail": [d[:300] for d in detail[:8]],
            "command": command[:COMMAND_MAX], "cut": len(command) > COMMAND_MAX, "question": question[:1200], "options": clean_opts, "ruled": ruled,
            "lines": raw[-40:], "sig": sig, "numbered": numbered}


def classify(lines):
    lines = [_strip_box(str(x or "")) for x in (lines or [])]
    p = _prompt(lines)
    if p:
        return {"state": "prompt", "prompt": p}
    tail = [ln for ln in lines[-12:]]
    if any(WORKING.search(ln) for ln in tail):
        return {"state": "working", "prompt": None}
    # the input box: a "❯" line with a rule above it, near the bottom
    for x in range(len(lines) - 1, max(-1, len(lines) - 10), -1):
        if INPUT.match(lines[x]) and x > 0 and any(RULE.match(lines[y]) for y in range(max(0, x - 2), x)):
            return {"state": "input", "prompt": None}
    return {"state": "unknown", "prompt": None}


# What Claude Code itself prints about the usage limit. Only the bottom of the screen is read (its latest message, the
# input box and the status lines under it), and only lines worded the way Claude Code words them. Nothing is worked
# out from them: the line is shown and said as it stands, so a reset time or a percentage is Claude Code's own.
USAGE_HIT = re.compile(r"\b(?:usage|session|weekly|5-hour|five-hour|daily|opus|sonnet|fable)\s+limit\s+(?:reached|hit)\b|"
                       r"\byou(?:'|’)ve\s+(?:hit|reached)\s+your\s+(?:\S+\s+){0,2}limit\b|\bout of (?:extra )?usage\b", re.I)
USAGE_NEAR = re.compile(r"\bapproaching\s+(?:your\s+)?(?:\S+\s+){0,2}limit\b|\b\d{1,3}\s?%\s+of\s+your\s+(?:\S+\s+){0,2}limit\b|"
                        r"\byou(?:'|’)ve\s+used\s+\d{1,3}\s?%|\bclose to\s+(?:your\s+)?(?:\S+\s+){0,2}limit\b", re.I)
_DECOR = re.compile(r"^[\s⎿│┃╭╮╰╯─━═●✻✶✳*·•>❯⚠]+|[\s│┃╭╮╰╯─━═]+$")


def usage(lines, tail=14):
    """{"kind": "hit" | "near", "line": what the screen says} or None."""
    rows = [_strip_box(str(x or "")) for x in (lines or [])]
    rows = [r for r in rows if r.strip()][-tail:]
    found = None
    for r in rows:
        t = _DECOR.sub("", r).strip()
        if not t or len(t) > 400:
            continue
        if USAGE_HIT.search(t):
            found = {"kind": "hit", "line": " ".join(t.split())[:160]}
        elif USAGE_NEAR.search(t) and not (found and found["kind"] == "hit"):
            found = {"kind": "near", "line": " ".join(t.split())[:160]}
    return found


def prompt_line(p):
    """One plain line for the board and for Luke to say: what the prompt wants."""
    if not p:
        return ""
    what = p.get("command") or (p.get("detail") or [""])[0] or p.get("title") or ""
    return " ".join(str(what).split())[:200]
