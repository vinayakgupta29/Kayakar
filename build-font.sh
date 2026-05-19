set -e

rm -rf ./fonts/*
echo "Cleaned Fonts"
# # Basic usage (uses default filenames
# python3 tools/build_kayakar_font_v21.py 

# Or with custom filenames
# python3 tools/build_kayakar_font_v22.py \
# --source font_forge_new_font.sfd \
# --output ./fonts/KayakarConlang-Regular.ttf
fontforge -script tools/build_kayakar_font_v22.py  \
 --source font_forge_new_font.sfd   --output-ttf KayakarConlang.ttf
echo "moving fonts"

mv *.ttf ./fonts/

echo "typst making ¬¬"

typst compile ./tests/varanmala.typ --font-path fonts/
typst compile ./tests/barahkhadi.typ --font-path fonts/
typst compile ./tests/test.typ --font-path fonts/
typst compile ./tests/purna.typ --font-path fonts/
