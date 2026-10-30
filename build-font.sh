#!/usr/bin/env bash
set -e

rm -rf ./fonts/*
echo "Cleaned Fonts"

fontforge -script tools/build_kayakar_font_v23.py \
    --source KayakarConlangv.sfd \
    --output-ttf KayakarConlag.ttf

echo "Fonts built in ./fonts/"

echo "Compiling typst tests..."

typst compile ./tests/varanmala.typ --font-path fonts/
typst compile ./tests/barahkhadi.typ --font-path fonts/
typst compile ./tests/test.typ --font-path fonts/
typst compile ./tests/purna.typ --font-path fonts/
typst compile ./tests/essay.typ --font-path fonts/

echo "Done! All tests compiled."
