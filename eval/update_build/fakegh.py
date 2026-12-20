"""A stand-in for GitHub's releases API and release downloads, on 127.0.0.1 (2026-12-19). Used by t_update.py and
t_install_oneline.py; nothing here reaches the network.

    srv = FakeGitHub(); srv.start()          srv.base = "http://127.0.0.1:<port>"
    srv.publish("1.1.0", files)               a release with luke-1.1.0.zip, .sha256 and manifest.json
    srv.status = 404                          the next answers to the API are 404 (a private repository)
    srv.hits                                  [(path, If-None-Match)] of every request
"""
import hashlib
import io
import json
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

REPO = "ssage19/luke-assistant"
from pathlib import Path  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "interface"))
import luke_sign  # noqa: E402

TEST_SEED = bytes(range(1, 33))                       # the stand-in releases' signing key (tests only)
TEST_PUB = luke_sign.public_key(TEST_SEED).hex()      # put in luke_update.SIGNING_KEYS by the tests


def make_zip(version, files, prefix=True, extra=None):
    """files: {relative path: bytes}. extra: {raw entry name: bytes} added as is (for unsafe entries)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        top = f"luke-{version}/" if prefix else ""
        if prefix:
            z.writestr(top, b"")
        for rel, data in sorted(files.items()):
            z.writestr(top + rel, data)
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return buf.getvalue()


class FakeGitHub:
    def __init__(self):
        self.status = 200
        self.release = None
        self.assets = {}                      # name -> bytes
        self.hits = []
        self.redirect = {}                    # asset name -> Location (to test refused redirects)
        self.etag = '"e1"'
        self.headers_404 = {}
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.hits.append((self.path, self.headers.get("If-None-Match")))
                api = f"/repos/{REPO}/releases/"
                if self.path.startswith(api):
                    if outer.status != 200:
                        self.send_response(outer.status)
                        for k, v in outer.headers_404.items():
                            self.send_header(k, v)
                        self.send_header("Content-Length", "2")
                        self.end_headers()
                        self.wfile.write(b"{}")
                        return
                    if outer.release is None:
                        self.send_response(404)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    want = self.path[len(api):]
                    if want.startswith("tags/") and want[5:] != outer.release["tag_name"]:
                        self.send_response(404)
                        self.send_header("Content-Length", "0")
                        self.end_headers()
                        return
                    if self.headers.get("If-None-Match") == outer.etag:
                        self.send_response(304)
                        self.end_headers()
                        return
                    body = json.dumps(outer.release, indent=2).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("ETag", outer.etag)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                name = self.path.rsplit("/", 1)[-1]
                if name in outer.redirect:
                    self.send_response(302)
                    self.send_header("Location", outer.redirect[name])
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if name in outer.assets and self.path.startswith(f"/{REPO}/releases/download/"):
                    body = outer.assets[name]
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def start(self):
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return self

    def stop(self):
        self.srv.shutdown()

    def publish(self, version, files, zip_bytes=None, sha=None, manifest=None, url_of=None, notes="New things.",
                tag=None, extra=None, min_updater=1, sig=None, raw_manifest=None):
        """A release of `version` whose package holds `files` (+ VERSION). sha / manifest override the published
        checksum file and manifest; url_of(name) overrides an asset's download address. sig: None = signed with
        TEST_SEED, False = no manifest.json.sig, a seed (32 bytes) = signed with that key, a str = that file's text.
        raw_manifest: the manifest's published bytes (after signing the normal ones: a manifest changed later)."""
        tag = tag or "v" + version
        files = dict(files)
        files.setdefault("VERSION", (version + "\n").encode())
        z = zip_bytes if zip_bytes is not None else make_zip(version, files, extra=extra)
        digest = hashlib.sha256(z).hexdigest()
        zname = f"luke-{version}.zip"
        man = manifest if manifest is not None else {"name": "luke", "version": version, "date": "2026-12-19",
                                                      "notes": notes, "zip": zname, "sha256": digest, "size": len(z),
                                                      "min_updater": min_updater, "repo": REPO}
        self.assets = {zname: z, zname + ".sha256": ((sha or digest) + "  " + zname + "\n").encode(),
                       "manifest.json": json.dumps(man).encode()}
        if sig is not False:
            if isinstance(sig, str):
                self.assets["manifest.json.sig"] = sig.encode()
            else:
                key = sig if isinstance(sig, bytes) else TEST_SEED
                self.assets["manifest.json.sig"] = luke_sign.sign(key, self.assets["manifest.json"]).hex().encode()
        if raw_manifest is not None:
            self.assets["manifest.json"] = raw_manifest
        url_of = url_of or (lambda n: f"{self.base}/{REPO}/releases/download/{tag}/{n}")
        self.release = {"tag_name": tag, "name": f"LUKE {version}", "body": notes, "draft": False, "prerelease": False,
                        "published_at": "2026-12-19T10:00:00Z", "html_url": f"{self.base}/{REPO}/releases/tag/{tag}",
                        "assets": [{"name": n, "browser_download_url": url_of(n), "size": len(b)} for n, b in self.assets.items()]}
        self.etag = '"e-' + digest[:8] + '"'
        return digest
