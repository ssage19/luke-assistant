"""2026-12-21 validation fix: a workbench job's file given as a folder and a kind ("*.csv in Downloads") counts as the
user's own words when the kind and the folder are both in what they said ("these three CSVs in Downloads")."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fixlib import sub  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sub(str(ROOT / "interface" / "luke_brain.py"), [
    ('''    for f in files:
        stem = os.path.splitext(os.path.basename(f))[0].lower()
        if stem and stem in low:''',
     '''    for f in files:
        if "*" in f:                                      # "*.csv in Downloads": the kind and the folder are his words
            words = [w for w in re.findall(r"[a-z0-9]+", f.lower()) if len(w) >= 3]
            if words and all(w in low for w in words):
                continue
            break
        stem = os.path.splitext(os.path.basename(f))[0].lower()
        if stem and stem in low:'''),
])
sub(str(ROOT / "interface" / "ui" / "src" / "js" / "51-workbench.js"), [
    ('''  for(const f of x.slice(2)){ const base=String(f).split(/[\\\\/]/).pop(), stem=base.replace(/\\.[^.]*$/,'').toLowerCase();''',
     '''  for(const f of x.slice(2)){
    if(String(f).includes('*')){ const ws=(String(f).toLowerCase().match(/[a-z0-9]+/g)||[]).filter(w=>w.length>=3);   // "*.csv in Downloads" (2026-12-21)
      if(ws.length && ws.every(w=>low.includes(w))) continue; return false; }
    const base=String(f).split(/[\\\\/]/).pop(), stem=base.replace(/\\.[^.]*$/,'').toLowerCase();'''),
])
print("applied")
