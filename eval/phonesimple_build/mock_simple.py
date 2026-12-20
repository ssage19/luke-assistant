"""eval/phoneux_build/mock_cards.py plus a conversation that shows the message style (2026-12-19): a long older reply
from Luke (folds), a run of four quiet lines (folds into one row), your lines and a short newest reply. Made-up
projects only. Never touches Luke (8750/8751/8755).

    python mock_simple.py --port 8766 --code 123456
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "phoneux_build"))
import mock_cards as MC  # noqa: E402

REPLY_LONG = ("Here is where things stand across your projects this morning.\n\n"
              "Kestrel Forge has two fixes ready for review: the controller's timeout and the panel colour.\n"
              "Heron Pass wants to commit and clean up two worktrees.\n"
              "Osprey Mill merged its branch and asks whether to push 47 commits.\n"
              "Wren Ledger is ready to tag the release.\n"
              "Heron Yard is still working on the planner tests.\n\n"
              "If you only have a minute, the push for Osprey Mill is the one thing that blocks other work.")


def main():
    add = MC.M.add_feed
    add({"kind": "you", "text": "what needs me this morning?", "via": "phone"})
    add({"kind": "luke", "text": REPLY_LONG, "turn": "t_long"})
    for name, ev, text in (("Heron Yard", "sent", "Sent to Heron Yard: carry on with the tests"),
                           ("Wren Ledger", "finished", "Wren Ledger has finished."),
                           ("Kestrel Forge", "opened", "Opened Kestrel Forge's last conversation."),
                           ("Heron Yard", "away", "Away mode is on: risky commands will ask you first.")):
        add({"kind": "event", "event": ev, "name": name, "text": text})
    real = MC.MP.main

    def tail():                                   # after mock_cards' own lines: the newest reply, short
        add({"kind": "luke", "text": "Done. I’ve passed that to Heron Pass.", "turn": "t_short"})
        real()
    MC.MP.main = tail
    MC.main()


if __name__ == "__main__":
    main()
