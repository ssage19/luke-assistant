"""The pairing QR code in the real PC page (headless Edge, the running Luke on 8750, every /phonelink and /setup route
stubbed). LUKE_PAGE_FILE=<worktree>\\interface\\ui\\index.html for a worktree's page. See t_pair_qr.py.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import t_pair_qr as T  # noqa: E402

if __name__ == "__main__":
    T.browser()
    print(f"\n{T.ok} passed, {T.bad} failed")
    sys.exit(1 if T.bad else 0)
