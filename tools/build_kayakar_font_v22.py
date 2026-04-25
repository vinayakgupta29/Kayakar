#!/usr/bin/env python3
"""
Kayakar Conlang Font Builder v22

FIXES:
- Increased word spacing (SPACE_WIDTH = 500)
- Proper left/right sidebearings for all base glyphs
- Preserves correct matra positioning from v21
"""

import argparse
from pathlib import Path
import fontforge
import psMat

FONT_FAMILY  = "KayakarConlang"
SPACE_WIDTH  = 600          # Increased for better word separation
SHIROREKHA_Y = 700

TARGET_WIDTH = 800          # Slightly wider base
PADDING      = 20           # Left/right padding within advance width

# ── Glyph lists ───────────────────────────────────────────────────────────────

VOWELS = [
    "uni0905","uni0906","uni0907","uni0908","uni0909","uni090A",
    "uni090B","uni090F","uni0910","uni0913","uni0914",
]

CONSONANTS = [
    "uni0915","uni0916","uni0917","uni0918","uni0919",
    "uni091A","uni091B","uni091C","uni091D","uni091E",
    "uni0924","uni0925","uni0926","uni0927","uni0928",
    "uni092A","uni092B","uni092C","uni092D","uni092E",
    "uni092F","uni0930","uni0932","uni0935",
    "uni0936","uni0938","uni0939",
]

MATRAS = [
    "uni093E","uni093F","uni0940","uni0941","uni0942",
    "uni0943","uni0947","uni0948","uni094B","uni094C",
]

MARKS = MATRAS + ["uni0902","uni0901","uni0903"]

FULL_WIDTH = VOWELS + CONSONANTS

# ── Helpers ───────────────────────────────────────────────────────────────────

def get_metrics(g):
    if not g.isWorthOutputting():
        return None
    bb = g.boundingBox()
    return {
        "xmin": bb[0], "ymin": bb[1],
        "xmax": bb[2], "ymax": bb[3],
        "width": g.width,
        "cx": (bb[0]+bb[2])/2,
        "natural_width": bb[2] - bb[0]
    }

# ── Normalize glyphs with proper sidebearings ─────────────────────────────────

def normalize(font):
    print("\n=== Normalizing Base Glyphs ===")
    usable_width = TARGET_WIDTH - 2 * PADDING

    for name in FULL_WIDTH:
        if name not in font:
            continue

        g = font[name]
        m = get_metrics(g)
        if not m:
            continue

        # Scale if glyph is wider than usable area
        if m["natural_width"] > usable_width:
            scale = usable_width / m["natural_width"]
            g.transform(psMat.scale(scale, 1.0))
            m = get_metrics(g)

        # Position horizontally: left sidebearing = PADDING
        current_left = m["xmin"]
        shift_x = PADDING - current_left
        g.transform(psMat.translate(shift_x, 0))
        m = get_metrics(g)

        # Align top to shirorekha
        shift_y = SHIROREKHA_Y - m["ymax"]
        g.transform(psMat.translate(0, shift_y))

        # Set advance width
        g.width = TARGET_WIDTH

        print(f"  {name}: width={TARGET_WIDTH}, left padding={PADDING}")

    # Zero-width marks
    for name in MARKS + ["uni094D"]:
        if name in font:
            font[name].width = 0

    print(f"  Marks set to zero width")

# ── Half forms (preserve sidebearings) ────────────────────────────────────────

def create_half_forms(font):
    print("\n=== Creating Half Forms ===")

    if "uni094D" not in font:
        print("  Missing halant!")
        return

    halant = font["uni094D"]

    for c in CONSONANTS:
        if c not in font:
            continue

        half_name = c + ".half"
        g = font.createChar(-1, half_name)
        g.clear()

        base = font[c]

        # Add consonant
        g.addReference(c)

        # Add halant at bottom-right
        bb = base.boundingBox()
        g.addReference("uni094D", psMat.translate(bb[2] - 80, bb[1] - 80))

        # Slight horizontal compression
        g.transform(psMat.scale(0.85, 1.0))

        g.width = base.width
        g.removeOverlap()
        g.addExtrema("all")
        g.round()

    print(f"  Created {len(CONSONANTS)} half forms")

# ── Anchors ───────────────────────────────────────────────────────────────────

def setup_anchors(font):
    print("\n=== Setting Anchors ===")

    font.addLookup("mark", "gpos_mark2base", None,
                   [["mark", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("mark", "mark_sub")

    font.addAnchorClass("mark_sub", "top")
    font.addAnchorClass("mark_sub", "bottom")

    # Base glyph anchors
    for gname in FULL_WIDTH:
        if gname not in font:
            continue
        g = font[gname]
        m = get_metrics(g)
        if not m:
            continue

        # Top anchor at shirorekha, centered
        g.addAnchorPoint("top", "base", TARGET_WIDTH/2, SHIROREKHA_Y)
        # Bottom anchor at glyph bottom, centered
        g.addAnchorPoint("bottom", "base", TARGET_WIDTH/2, m["ymin"])

    # Mark anchors
    for gname in MARKS:
        if gname not in font:
            continue
        g = font[gname]
        bb = g.boundingBox()
        cx = (bb[0] + bb[2]) / 2

        # Top of mark attaches to top of base
        g.addAnchorPoint("top", "mark", cx, bb[1])
        # Bottom of mark attaches to bottom of base
        g.addAnchorPoint("bottom", "mark", cx, bb[3])

    # Halant anchor
    if "uni094D" in font:
        g = font["uni094D"]
        bb = g.boundingBox()
        cx = (bb[0] + bb[2]) / 2
        g.addAnchorPoint("bottom", "mark", cx, bb[3])

    print("  Anchors configured")

# ── OpenType ──────────────────────────────────────────────────────────────────

def setup_opentype(font):
    print("\n=== Setting OpenType Features ===")

    # Clear existing
    for l in list(font.gsub_lookups):
        font.removeLookup(l)
    for l in list(font.gpos_lookups):
        font.removeLookup(l)

    # 1. HALF feature
    font.addLookup("half", "gsub_ligature", None,
                   [["half", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("half", "half_sub")

    for c in CONSONANTS:
        half = c + ".half"
        if half in font:
            font[half].addPosSub("half_sub", (c, "uni094D"))

    print("  'half' feature configured")

    # 2. Ligatures (akhn) - if present
    font.addLookup("akhn", "gsub_ligature", None,
                   [["akhn", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("akhn", "akhn_sub")

    ligs = [
        ("uni0915","uni094D","uni0936"),  # ksha
        ("uni0924","uni094D","uni0930"),  # tra
        ("uni091C","uni094D","uni091E"),  # jnya
    ]

    for seq in ligs:
        name = "_".join(seq)
        if name in font:
            font[name].addPosSub("akhn_sub", seq)
            print(f"  Added ligature: {name}")

    # 3. MARK positioning (fallback)
    font.addLookup("mark", "gpos_mark2base", None,
                   [["mark", [["deva", ["dflt"]]]]])
    font.addLookupSubtable("mark", "mark_sub")

    print("  OpenType setup complete")

# ── Metadata ──────────────────────────────────────────────────────────────────

def setup_metadata(font):
    print("\n=== Font Metadata ===")
    font.familyname = FONT_FAMILY
    font.fullname   = FONT_FAMILY + " Regular"
    font.fontname   = FONT_FAMILY + "-Regular"
    font.version    = "1.000"
    font.copyright  = "Copyright (c) 2026"
    font.em         = 1000
    font.ascent     = 800
    font.descent    = 200

    font.sfnt_names = (
        ("English (US)", "Family", FONT_FAMILY),
        ("English (US)", "Fullname", f"{FONT_FAMILY} Regular"),
    )

    # Space glyph with increased width
    space = font.createChar(32, "space")
    space.width = SPACE_WIDTH

    print(f"  Family: {FONT_FAMILY}")
    print(f"  Space width: {SPACE_WIDTH}")

# ── Final Cleanup ─────────────────────────────────────────────────────────────

def final_cleanup(font):
    print("\n=== Final Cleanup ===")
    count = 0
    for g in font.glyphs():
        if not g.isWorthOutputting():
            continue
        try:
            g.correctDirection()
            g.removeOverlap()
            g.addExtrema("all")
            g.round()
            count += 1
        except Exception:
            pass
    print(f"  Cleaned {count} glyphs")

# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="font_forge_new_font.sfd")
    parser.add_argument("--output-sfd", default="KayakarConlang.sfd")
    parser.add_argument("--output-ttf", default="KayakarConlang.ttf")
    args = parser.parse_args()

    src = Path(args.source)
    if not src.exists():
        print(f"Error: {src} not found")
        return 1

    print(f"Opening {src} ...")
    font = fontforge.open(str(src))

    setup_metadata(font)
    normalize(font)
    create_half_forms(font)
    setup_anchors(font)
    setup_opentype(font)
    final_cleanup(font)

    print(f"\nSaving {args.output_sfd} ...")
    font.save(args.output_sfd)
    print(f"Generating {args.output_ttf} ...")
    font.generate(args.output_ttf)

    print(f"\n✅ Done -> {args.output_ttf}")
    print(f"\nSettings used:")
    print(f"  Base glyph width: {TARGET_WIDTH}")
    print(f"  Left/right padding: {PADDING}")
    print(f"  Space width: {SPACE_WIDTH}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())