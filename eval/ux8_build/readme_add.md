### What changed on 2026-12-14 (late): the Enter, and eight smaller things

- **He presses Enter at Claude Code's channel warning for you.** Every window Luke opens for a project stops at
  "WARNING: Loading development channels … 1. I am using this for local development". Luke now confirms that one
  warning himself, once per window, and only in a window he opened: he reads that window's own screen, presses only
  when the warning is all that is there (with option 1 selected and only his channel listed), and types into that
  window alone, never into whatever you are using. Any other prompt (trusting a folder, "Resume this conversation?",
  a permission) is left for you, and he says the window needs you. Each press is written to `logs\channel_enter.log`.
  To switch it off, start the server with `LUKE_NO_CHANNEL_ENTER=1`.
- **The new window no longer takes your keyboard.** It opens minimised in the taskbar (in the classic console, not
  Windows Terminal) and comes up behind the window you are using once the warning is answered.
- **He tells you when a session you messaged answers** ("Heron Yard has answered.", once), and "what did it say?"
  gets a short summary of its latest reply, read from its transcript on this PC.
- **"Send it?" survives a correction.** "Read that back", "no, make it …", "also …" keep the message; anything else
  keeps it for two minutes and he offers it again afterwards. A plain no still lets it go.
- **A project in focus.** Naming one project, sending to it or "focus on X" makes it the one "it" means ("tell it to
  …", "what did it say?"); shown beside the state in the header; it lapses after fifteen minutes or "clear the focus".
  A message routed by focus always asks "Send it?" and names the project.
- **Long instructions.** "Take this down for X" (or "tell X" with nothing after it) starts taking dictation: pauses of
  up to 2.5 s do not end it, no name is needed, "scratch that" removes the last part, "that's it" (or six seconds of
  quiet) ends it, then the usual question. A spoken "tell X to …" also waits 1.5 s longer for the rest.
- **By voice now too:** the "which one?" chooser, "carry on", "voice off/on", "clear the screen" (he asks first).
- **The line under the input box is a live status** (LISTENING, HEARING YOU, WAITING FOR YOUR YES · X, TAKING THIS
  DOWN …), amber when he is waiting on you. The key list moved to Settings ("Keys"). Nothing on screen tells you
  what to say any more (placeholder, idle line, suggestion chips, settings wording).
- **Board:** with five or more projects the quiet ones take one line each; click one to open it.
- **He never leaves a claim standing:** if his reply said he opened, switched, saved or sent something that was not
  done, he says so, or asks you whether to do it.

