"""Speak text aloud with Piper (offline, open-source TTS). Windows playback via winsound.

Usage:
  python speak.py "Hello sir, systems are online."
  echo "some text" | python speak.py
  python speak.py --voice en_GB-alan-medium --out reply.wav "saved and played"
"""
import argparse
import subprocess
import sys
import tempfile
import winsound
from pathlib import Path

HERE = Path(__file__).parent
PIPER = HERE / "piper" / "piper" / "piper.exe"
MODELS = HERE / "models"
DEFAULT_VOICE = "en_GB-alan-medium"


def synth(text: str, voice: str, out_path: Path) -> None:
    model = MODELS / f"{voice}.onnx"
    if not model.exists():
        sys.exit(f"voice model not found: {model}")
    if not PIPER.exists():
        sys.exit(f"piper.exe not found: {PIPER}")
    subprocess.run([str(PIPER), "--model", str(model), "--output_file", str(out_path)],
                   input=text.encode("utf-8"), check=True, cwd=str(PIPER.parent))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="*", help="text to speak (or pipe via stdin)")
    ap.add_argument("--voice", default=DEFAULT_VOICE)
    ap.add_argument("--out", type=Path, help="keep the wav at this path")
    ap.add_argument("--no-play", action="store_true", help="synthesize only, don't play")
    args = ap.parse_args()

    text = " ".join(args.text).strip() or sys.stdin.read().strip()
    if not text:
        sys.exit("no text given")

    out = args.out or Path(tempfile.gettempdir()) / "luke_speak.wav"
    synth(text, args.voice, out)
    if not args.no_play:
        winsound.PlaySound(str(out), winsound.SND_FILENAME)
    print(f"spoke {len(text)} chars -> {out}")


if __name__ == "__main__":
    main()
