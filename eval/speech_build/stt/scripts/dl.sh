#!/bin/bash
# downloads sherpa-onnx model archives from the k2-fsa GitHub release "asr-models"
cd /d/LUKE/eval/speech_build/stt/models
B=https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models
for n in "$@"; do
  if [ -d "$n" ]; then echo "have $n"; continue; fi
  curl -sL --fail -o "$n.tar.bz2" "$B/$n.tar.bz2" && mkdir -p "$n" && tar -xjf "$n.tar.bz2" -C "$n" && rm "$n.tar.bz2" && echo "ok $n" || echo "FAIL $n"
done
for f in silero_vad.onnx silero_vad_v5.onnx ten-vad.onnx; do [ -f $f ] || curl -sL --fail -o $f $B/$f; done
echo done
