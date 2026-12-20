"""Prints every measured voice in one table and writes results\\voices.json.   venv\\Scripts\\python.exe collate.py"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.stdout.reconfigure(encoding="utf-8")
rows = []
for f in sorted((HERE / "results" / "engines").glob("*.json")):
    r = json.loads(f.read_text(encoding="utf-8"))
    rows.append({k: r.get(k) for k in ("label", "wrong_clean_pct", "wrong_far_pct", "wrong_clean", "wrong_far", "words", "sentence_s_median", "sentence_s_max",
                                       "first_clause_s", "rtf_median", "words_per_min", "pitch_hz", "rss_mb", "load_s", "lead_silence_s", "tail_silence_s",
                                       "other_cpu_pct_before", "torch_gpu_peak_mb", "nvidia_smi_delta_mb", "sample_rate")})
rows.sort(key=lambda r: (r["wrong_clean"] + r["wrong_far"], r["sentence_s_median"]))
print(f"{'voice':42} {'wrong clean':>11} {'far':>6} {'s/sentence':>10} {'clause':>7} {'wpm':>4} {'pitch':>6} {'RAM MB':>7} {'load s':>7} {'lead':>5} {'tail':>5}")
for r in rows:
    print(f"{r['label']:42} {r['wrong_clean_pct']:>10}% {r['wrong_far_pct']:>5}% {r['sentence_s_median']:>10} {r['first_clause_s']:>7} {r['words_per_min']:>4} "
          f"{str(r['pitch_hz']):>6} {r['rss_mb']:>7} {r['load_s']:>7} {r['lead_silence_s']:>5} {r['tail_silence_s']:>5}")
(HERE / "results" / "voices.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
