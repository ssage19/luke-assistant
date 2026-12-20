# LUKE's logo and icons

`luke-mark.png` is the logo: the word LUKE in outlined rounded letters over a ring, white on a transparent background
(made with an image tool, chosen 2026-12-18). Everything else is built from it:

    python interface\icon\build_icons.py        (needs Pillow and numpy)

It writes the rounded app icon (`luke-icon-1024.png`), `ui\luke.ico` (PC window, taskbar, desktop shortcut), the page's
tab icon, the toolbar's `ui\logo-mark.png` (white, used as a CSS mask so it takes the text colour), the web app's icons
(rounded 192/512, full-bleed maskable and apple-touch, the white notification badge), and Android's adaptive-icon
foreground and notification icon (`res\drawable-nodpi\`; the tile behind it is `res\drawable\ic_launcher_bg.xml`).
`sizes-preview.png` shows the icon at real sizes. Replace `luke-mark.png` and run the script to change them all; then
rebuild the page (`ui\build_page.py`) and the Android app (`android\build.ps1`).
