#!/bin/bash
echo "Retired 2026-12-16: the page is built from interface/ui/src by interface/ui/build_page.py."; exit 1
# Rebuilds the page from the original (backups) with patch_page.py, checks its script, and only then installs it.
set -e
cd /d/LUKE/eval/handsfree_build
cp backups/index.html.before-handsfree work/index.new.html
python patch_page.py 'D:\LUKE\eval\handsfree_build\work\index.new.html'
python patch_page_review.py 'D:\LUKE\eval\handsfree_build\work\index.new.html'
python patch_page_accept.py 'D:\LUKE\eval\handsfree_build\work\index.new.html'
python extract.py work/index.new.html work/page_new.js
node --check work/page_new.js
if [ "$1" = install ]; then cp work/index.new.html /d/LUKE/interface/ui/index.html; echo installed; else echo built-only; fi
