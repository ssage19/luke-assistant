import os, sys
os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"; os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
from faster_whisper.utils import download_model
for n in sys.argv[1:]:
    p = download_model(n, output_dir=rf"D:\LUKE\eval\speech_build\stt\models\fw\{n}")
    print("ok", n, p, flush=True)
