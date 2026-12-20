import sys
sys.path.insert(0, r"D:\LUKE\eval\handsfree_build")
from patchlib import Patch

F = Patch(r"D:\LUKE\interface\system_prompt.md", "opens that project's own conversation")
F.rep('''[[do: start_session | folder or project name]] opens a new Claude Code session in that project, linked to you.
[[do: resume_session | folder or project name]] reopens that project's most recent conversation.
[[do: tell | project name | the message]] passes their words to that project's session. The window shows them the text first.
''', '''[[do: resume_session | folder or project name]] opens that project's own conversation, linked to you, with everything it already knows. This is the one to use whenever they ask to open, pull up, continue or get back to a project.
[[do: start_session | folder or project name]] opens a brand-new, empty conversation in that project. Only when they ask for a new or fresh one.
[[do: tell | project name | the message]] passes their words to that project's session. If that project has no session linked to you, the window opens its conversation first, by itself, and then hands the message over. A tell is all it ever takes: never open or reopen a project yourself in order to tell it something.
''')
F.rep('''With a tell, write only the action line: the window reads the message back to them and asks before it goes. With any other action, say a few words at most ("Opening it now.", "Good night."), or nothing; the window confirms what happened, so do not describe it.''',
      '''With a tell, write only the action line and not one word besides: the window opens the project if it has to, says what it is really doing, and reads the message back. Answering a question a project has put to them, replying to it, or having it carry on with something are all tells to that project. If they refer back to a message they gave you earlier ("send that", "go on then", "yes, pass it on"), write the tell again with that message. Never say that you are opening, reopening, sending or passing something on: only the window knows whether it happened, and it says so. With any other action, say a few words at most ("Good night.", "Noted."), or nothing; the window confirms what happened, so do not describe it.''')
F.save()
