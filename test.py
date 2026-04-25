#!/usr/bin/env python3

"""Deep diagnostic of font contents."""

import fontforge

font = fontforge.open("font_forge_new_font.sfd")

print("=== Font Basic Info ===")
print(f"Family: {font.familyname}")
print(f"Full name: {font.fullname}")
print(f"Glyph count: {len(list(font.glyphs()))}")
print(f"Encoding: {font.encoding}")

print("\n=== Checking Devanagari Glyphs (U+0900-U+097F) ===")
devanagari_found = []
for code in range(0x0900, 0x0980):
    if code in font:
        glyph = font[code]
        if glyph.isWorthOutputting():
            devanagari_found.append((code, glyph.glyphname))

print(f"Found {len(devanagari_found)} Devanagari glyphs")
for code, name in devanagari_found[:20]:
    char = chr(code)
    print(f"  U+{code:04X} '{char}': {name}")

print("\n=== Checking Specific Glyphs ===")
test_glyphs = ["uni0915", "uni093F", "uni0941", "uni0905"]
for name in test_glyphs:
    if name in font:
        g = font[name]
        bbox = g.boundingBox()
        print(f"{name}: unicode=U+{g.unicode:04X}, width={g.width}, bbox=({bbox[0]:.0f},{bbox[1]:.0f})-({bbox[2]:.0f},{bbox[3]:.0f})")
    else:
        print(f"{name}: NOT FOUND")

print("\n=== First 30 Glyphs in Font ===")
for i, glyph in enumerate(font.glyphs()):
    if i >= 30:
        break
    if glyph.unicode > 0:
        char = chr(glyph.unicode) if glyph.unicode < 0x110000 else "?"
    else:
        char = "-"
    print(f"  {glyph.glyphname}: U+{glyph.unicode:04X} '{char}'")
