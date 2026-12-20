"""Lets the browser suites test a page other than the one the running Luke serves.

    LUKE_PAGE_FILE=D:\\path\\to\\interface\\ui\\index.html  python eval\\brain_build\\t_brain_page.py

With LUKE_PAGE_FILE set, the root document (http://127.0.0.1:8750/ and /index.html) is answered with that file;
every other request still goes to the running Luke (each suite stubs what it acts on). Without it, nothing changes.
Used for a page built in a git worktree, which the running Luke (serving the main checkout) does not see.
"""
import os
from pathlib import Path

LUKE = "http://127.0.0.1:8750"


def page_bytes(default=None):
    """The page to serve in place of Luke's own: LUKE_PAGE_FILE, else `default` (a path), else None."""
    f = os.environ.get("LUKE_PAGE_FILE") or default
    return Path(f).read_bytes() if f else None


def use_page_file(target):
    """Route Luke's root document to LUKE_PAGE_FILE on a Playwright page or context. Returns the path used, or ''."""
    f = os.environ.get("LUKE_PAGE_FILE")
    if not f:
        return ""
    body = Path(f).read_bytes()
    for url in (LUKE + "/", LUKE + "/index.html"):
        target.route(url, lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=body))
    return f
