# Third-party notices

LUKE is MIT-licensed (`LICENSE`). It includes, adapts or downloads the following, each under its own licence.

| What | Where | Licence |
|---|---|---|
| xterm.js and its fit addon | `interface/ui/vendor/` (copies and licences there) | MIT |
| Project Nayuki's [QR Code generator library](https://www.nayuki.io/page/qr-code-generator-library) (TypeScript edition, commit 9a217d4, compiled unchanged), for the pairing QR code | `interface/ui/src/js/39-qrcode.js` (its notice is at the top of the copy) | MIT, Copyright (c) Project Nayuki |
| Design tokens and guidance adapted from [apple-design-skill](https://github.com/dickwu/apple-design-skill): the colour, type, spacing, radius and motion values and the review and build process, adjusted where the contrast check asked for it | `docs/design.md`, `interface/ui/src/css/00-tokens.css`, the web app's and the Android app's themes | MIT, © its authors |
| Icons from [Lucide](https://lucide.dev), inlined as SVG / drawn as vectors | the page, the web app, the Android app (`Lucide-LICENSE.txt` there) | ISC (below) |
| Fonts used by the earlier HUD look, still shipped for the older pages (`classic.html`, `nightdesk.html`) | `interface/ui/fonts/` | SIL Open Font License 1.1 |
| Speech models (downloaded by `setup.py`, not in the repository): NVIDIA Parakeet TDT 0.6B v2 (sherpa-onnx build), faster-whisper base.en, Kokoro 82M, Piper voices | `interface/voice/` | CC-BY-4.0, MIT, Apache-2.0, per voice |

LUKE is not affiliated with, endorsed by or sponsored by Anthropic. It works with Claude Code, Anthropic's command-line
tool, which users install and sign in to themselves. "Claude" and "Claude Code" are Anthropic's trademarks. Apple's
Human Interface Guidelines inspired the design; LUKE is not affiliated with or endorsed by Apple and uses no Apple logo,
product image, SF font or SF Symbol.

## Lucide licence

ISC License. Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of Feather (MIT). All other
copyright (c) for Lucide are held by Lucide Contributors 2022. Permission to use, copy, modify, and/or distribute this
software for any purpose with or without fee is hereby granted, provided that the above copyright notice and this
permission notice appear in all copies. THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE
LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE,
DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION
WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.
