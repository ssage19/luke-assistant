#!/bin/bash
echo "Retired 2026-12-16: the page is built from interface/ui/src by interface/ui/build_page.py."; exit 1
# Rebuilds the page: the hands-free chain from its original, then ux8 on top; checks the script; installs with "install".
set -e
cd /d/LUKE/eval/handsfree_build
bash build_page.sh >/dev/null
cd /d/LUKE/eval/ux8_build
cp ../handsfree_build/work/index.new.html work/index.new.html
python patch_page_ux8.py 'D:\LUKE\eval\ux8_build\work\index.new.html'
python ../handsfree_build/extract.py work/index.new.html work/page_new.js
node --check work/page_new.js
if [ "$1" = install ]; then cp work/index.new.html /d/LUKE/interface/ui/index.html; echo installed; else echo built-only; fi
