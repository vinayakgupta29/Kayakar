#!/usr/bin/env python3
"""
Kayakar Conlang Font Builder v23 candidate

Non-destructive candidate based on v22 with three builder-side fixes:
- normalize raw conjunct glyphs such as uni0915_uni094D_uni0936
- add mark-to-ligature anchors/lookups so conjuncts can take matras/halant
- build half forms by scaling only the consonant, then placing halant
"""

import argparse
from pathlib import Path

import fontforge
import psMat

FONT_FAMILY = "KayakarConlang"
SPACE_WIDTH = 600
SHIROREKHA_Y = 700

TARGET_WIDTH = 800
PADDING = 20

DEFAULT_HALF_SCALE = 0.85
HALF_SCALE_OVERRIDES = {
    "uni0935": 0.90,  # va stays a little wider than the default half-form squeeze
}
HALANT_X_PAD = 40
HALANT_Y_PAD = 80

VOWELS = [
    "uni0905", "uni0906", "uni0907", "uni0908", "uni0909", "uni090A",
    "uni090B", "uni090F", "uni0910", "uni0913", "uni0914",
]

CONSONANTS = [
    "uni0915", "uni0916", "uni0917", "uni0918", "uni0919",
    "uni091A", "uni091B", "uni091C", "uni091D", "uni091E",
    "uni0924", "uni0925", "uni0926", "uni0927", "uni0928",
    "uni092A", "uni092B", "uni092C", "uni092D", "uni092E",
    "uni092F", "uni0930", "uni0932", "uni0935",
    "uni0936", "uni0938", "uni0939",
]

MATRAS = [
    "uni093E", "uni093F", "uni0940", "uni0941", "uni0942",
    "uni0943", "uni0947", "uni0948", "uni094B", "uni094C",
]

MARKS = MATRAS + ["uni0902", "uni0901", "uni0903"]
FULL_WIDTH = VOWELS + CONSONANTS

LIGATURES = [
    ("uni0915", "uni094D", "uni0936"),  # ksha
    ("uni0924", "uni094D", "uni0930"),  # tra
    ("uni091C", "uni094D", "uni091E"),  # jnya
]


def get_metrics(glyph):
    if not glyph.isWorthOutputting():
        return None
    xmin, ymin, xmax, ymax = glyph.boundingBox()
    return {
        "xmin": xmin,
        "ymin": ymin,
        "xmax": xmax,
        "ymax": ymax,
        "width": glyph.width,
        "cx": (xmin + xmax) / 2,
        "natural_width": xmax - xmin,
    }


def ligature_glyph_names(font):
    names = {"_".join(seq) for seq in LIGATURES if "_".join(seq) in font}
    for glyph in font.glyphs():
        if glyph.isWorthOutputting() and "_uni094D_" in glyph.glyphname:
            names.add(glyph.glyphname)
    return sorted(names)


def normalize(font):
    print("\n=== Normalizing Base Glyphs ===")
    usable_width = TARGET_WIDTH - (2 * PADDING)
    width_glyphs = FULL_WIDTH + ligature_glyph_names(font)

    for name in width_glyphs:
        if name not in font:
            continue

        glyph = font[name]
        metrics = get_metrics(glyph)
        if not metrics:
            continue

        if metrics["natural_width"] > usable_width:
            scale = usable_width / metrics["natural_width"]
            glyph.transform(psMat.scale(scale, 1.0))
            metrics = get_metrics(glyph)

        shift_x = PADDING - metrics["xmin"]
        glyph.transform(psMat.translate(shift_x, 0))
        metrics = get_metrics(glyph)

        shift_y = SHIROREKHA_Y - metrics["ymax"]
        glyph.transform(psMat.translate(0, shift_y))
        glyph.width = TARGET_WIDTH

        print(f"  {name}: width={TARGET_WIDTH}, left padding={PADDING}")

    for name in MARKS + ["uni094D"]:
        if name in font:
            font[name].width = 0

    print("  Marks set to zero width")


def create_half_forms(font):
    print("\n=== Creating Half Forms ===")

    if "uni094D" not in font:
        print("  Missing halant")
        return

    created = 0
    for consonant in CONSONANTS:
        if consonant not in font:
            continue

        half_name = consonant + ".half"
        glyph = font[half_name] if half_name in font else font.createChar(-1, half_name)
        glyph.clear()

        base = font[consonant]
        scale = HALF_SCALE_OVERRIDES.get(consonant, DEFAULT_HALF_SCALE)
        bbox = base.boundingBox()
        scaled_xmax = bbox[2] * scale
        halant_x = scaled_xmax - HALANT_X_PAD
        halant_y = bbox[1] - HALANT_Y_PAD

        glyph.addReference(consonant, psMat.scale(scale, 1.0))
        glyph.addReference("uni094D", psMat.translate(halant_x, halant_y))
        glyph.width = base.width
        glyph.removeOverlap()
        glyph.addExtrema("all")
        glyph.round()
        created += 1

    print(f"  Created {created} half forms")


def clear_lookups(font, *, gsub=False, gpos=False):
    if gsub:
        for lookup in list(font.gsub_lookups):
            font.removeLookup(lookup)
    if gpos:
        for lookup in list(font.gpos_lookups):
            font.removeLookup(lookup)


def setup_gsub(font):
    print("\n=== Setting GSUB Features ===")
    clear_lookups(font, gsub=True)

    font.addLookup("half", "gsub_ligature", None, [["half", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("half", "half_sub")

    for consonant in CONSONANTS:
        half_name = consonant + ".half"
        if half_name in font:
            font[half_name].addPosSub("half_sub", (consonant, "uni094D"))

    font.addLookup("akhn", "gsub_ligature", None, [["akhn", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("akhn", "akhn_sub")

    for seq in LIGATURES:
        ligature_name = "_".join(seq)
        if ligature_name in font:
            font[ligature_name].addPosSub("akhn_sub", seq)
            print(f"  Added ligature: {ligature_name}")

    print("  GSUB setup complete")


def setup_gpos_and_anchors(font):
    print("\n=== Setting GPOS + Anchors ===")
    clear_lookups(font, gpos=True)

    font.addLookup("mark_base", "gpos_mark2base", None, [["mark", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("mark_base", "mark_base_sub")
    font.addAnchorClass("mark_base_sub", "top_base")
    font.addAnchorClass("mark_base_sub", "bottom_base")

    font.addLookup("mark_liga", "gpos_mark2ligature", None, [["mark", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("mark_liga", "mark_liga_sub")
    font.addAnchorClass("mark_liga_sub", "top_liga")
    font.addAnchorClass("mark_liga_sub", "bottom_liga")

    for name in FULL_WIDTH:
        if name not in font:
            continue
        glyph = font[name]
        metrics = get_metrics(glyph)
        if not metrics:
            continue
        glyph.addAnchorPoint("top_base", "base", metrics["cx"], SHIROREKHA_Y)
        glyph.addAnchorPoint("bottom_base", "base", metrics["cx"], metrics["ymin"])

    for name in ligature_glyph_names(font):
        glyph = font[name]
        metrics = get_metrics(glyph)
        if not metrics:
            continue
        glyph.addAnchorPoint("top_liga", "ligature", metrics["cx"], SHIROREKHA_Y, 0)
        glyph.addAnchorPoint("bottom_liga", "ligature", metrics["cx"], metrics["ymin"], 0)

    for name in MARKS:
        if name not in font:
            continue
        glyph = font[name]
        xmin, ymin, xmax, ymax = glyph.boundingBox()
        cx = (xmin + xmax) / 2
        glyph.addAnchorPoint("top_base", "mark", cx, ymin)
        glyph.addAnchorPoint("bottom_base", "mark", cx, ymax)
        glyph.addAnchorPoint("top_liga", "mark", cx, ymin)
        glyph.addAnchorPoint("bottom_liga", "mark", cx, ymax)

    if "uni094D" in font:
        glyph = font["uni094D"]
        xmin, _ymin, xmax, ymax = glyph.boundingBox()
        cx = (xmin + xmax) / 2
        glyph.addAnchorPoint("bottom_base", "mark", cx, ymax)
        glyph.addAnchorPoint("bottom_liga", "mark", cx, ymax)

    print("  Anchor setup complete")


def setup_metadata(font):
    print("\n=== Font Metadata ===")
    font.familyname = FONT_FAMILY
    font.fullname = FONT_FAMILY + " Regular"
    font.fontname = FONT_FAMILY + "-Regular"
    font.version = "1.000"
    font.copyright = "Copyright (c) 2026"
    font.em = 1000
    font.ascent = 800
    font.descent = 200

    font.sfnt_names = (
        ("English (US)", "Family", FONT_FAMILY),
        ("English (US)", "Fullname", f"{FONT_FAMILY} Regular"),
    )

    space = font[32] if 32 in font else font.createChar(32, "space")
    space.width = SPACE_WIDTH

    print(f"  Family: {FONT_FAMILY}")
    print(f"  Space width: {SPACE_WIDTH}")


def final_cleanup(font):
    print("\n=== Final Cleanup ===")
    cleaned = 0
    for glyph in font.glyphs():
        if not glyph.isWorthOutputting():
            continue
        try:
            glyph.correctDirection()
            glyph.removeOverlap()
            glyph.addExtrema("all")
            glyph.round()
            cleaned += 1
        except Exception:
            pass
    print(f"  Cleaned {cleaned} glyphs")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="font_forge_new_font.sfd")
    parser.add_argument("--output-sfd", default="gpt-generated/KayakarConlang-v23-candidate.sfd")
    parser.add_argument("--output-ttf", default="gpt-generated/KayakarConlang-v23-candidate.ttf")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists():
        print(f"Error: {source} not found")
        return 1

    print(f"Opening {source} ...")
    font = fontforge.open(str(source))

    setup_metadata(font)
    normalize(font)
    create_half_forms(font)
    setup_gsub(font)
    setup_gpos_and_anchors(font)
    final_cleanup(font)

    print(f"\nSaving {args.output_sfd} ...")
    font.save(args.output_sfd)
    print(f"Generating {args.output_ttf} ...")
    font.generate(args.output_ttf)

    print(f"\nDone -> {args.output_ttf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
