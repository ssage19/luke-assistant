#!/bin/bash
# Trimmed queue (the machine is saturated by other jobs; the full queue was too slow). One process per voice.
cd /d/LUKE/eval/speech_build/tts
V=models/kokoro-blends/voices-luke.bin
run(){ venv/Scripts/python.exe bench_engines.py "$@" 2>&1 | grep -a -v "WARNING\|Deprecat\|OOV\|from piper\|you don't need\|warn\|Weight\|super" | tail -2 >> results/run_rest.log; }
for s in 0 1 2 3 4 5 6 7 8 9; do run supertonic3-$s supertonic $s; done
for s in 0 2 4 6; do run kitten-mini-v08-$s kitten $s; done
run kitten2-mini-vincent kitten2 Vincent
run kitten2-mini-otis kitten2 Otis
run kokoro-lexicon-george kokoro 26
run kokoro-g2p-george kokoro-g2p 26
run kokoro-g2p-daniel kokoro-g2p 24
run kokoro-g2p-blend-george60-daniel40 kokoro-g2p 53 8 $V
run kokoro-g2p-blend-george50-fable50 kokoro-g2p 52 8 $V
run kokoro-g2p-fable kokoro-g2p 25
run kokoro-g2p-lewis kokoro-g2p 27
echo ALLDONE >> results/run_rest.log
