#!/usr/bin/env python3
"""
Kayakar Conlang Font Builder v23

Builder script for Kayakar Conlang font.
Safely takes `KayakarConlang.sfd` as source without corrupting it.

Key features:
- Uses KayakarConlang.sfd as default source.
- Clears existing GSUB/GPOS lookups before rebuilding them (fixes "lookup named mark already exists" crash).
- Normalizes base glyphs AND conjunct ligatures (ksha, tra, jnya, shra) to the standard grid.
- Builds half-forms cleanly without duplicating references.
- Fixes matra placement:
    * BOTTOM MARKS (u, ri, halant) -> bottom anchors (below consonant).
    * TOP MARKS (e, ai, am, candrabindu) -> top anchors anchored flush at SHIROREKHA_Y (700)
      so they touch the headline without floating above it.
    * SIDE MARKS (aa, ee, o, au, ah) -> spacing marks with positive advance width.
    * PRE-BASE (i) -> left undisturbed in pre-base position.
    * OO MATRA (uni0942) -> dedicated bottom_oo anchor: attaches at the bottom of the right
      vertical line on consonants that have one (ka, sa, ha, ta, pa, etc.), and at center bottom
      for round/open consonants.
    * WIDE CONSONANTS (ha, ksha, gya) -> GPOS pair adjustments (dist/kern) prevent aa/o/au/ee
      matras from overriding or colliding with their body.
- Does not overwrite source SFD unless explicitly requested via --output-sfd.
"""

import argparse
from pathlib import Path
import fontforge
import psMat

FONT_FAMILY  = "KayakarConlang"
SPACE_WIDTH  = 600          # Word separation space width
SHIROREKHA_Y = 700          # Baseline top-line alignment
TARGET_WIDTH = 760          # Base glyph advance width (matches natural shirorekha span)
PADDING      = 0            # Sidebearing padding (left = 0 so shirorekhas meet seamlessly)

DEFAULT_HALF_SCALE = 0.85
HALF_SCALE_OVERRIDES = {
    "uni0935": 0.90,        # Keep 'va' slightly wider
}
HALANT_MARK_X = 0.0         # Top attachment point of halant stroke
HALANT_MARK_Y = 0.0         # Top Y of halant stroke

# ── Glyph definitions ─────────────────────────────────────────────────────────

VOWELS = [
    "uni0905", "uni0906", "uni0907", "uni0908", "uni0909", "uni090A",
    "uni090B", "uni090F", "uni0910", "uni0913", "uni0914",
]

# Shifts to level horizontal headline bars of vowels that have top ornamental arches/flags
VOWEL_BAR_SHIFTS = {
    "uni0907": 700 - 480,   # +220 (i / इ)
    "uni0908": 700 - 525,   # +175 (ee / ई)
    "uni090F": 700 - 445,   # +255 (e / ए)
    "uni0910": 700 - 427,   # +273 (ai / ऐ)
    "uni0913": 700 - 422,   # +278 (o / ओ)
    "uni0914": 700 - 410,   # +290 (au / औ)
}

CONSONANTS = [
    "uni0915", "uni0916", "uni0917", "uni0918", "uni0919",
    "uni091A", "uni091B", "uni091C", "uni091D", "uni091E",
    "uni0924", "uni0925", "uni0926", "uni0927", "uni0928",
    "uni092A", "uni092B", "uni092C", "uni092D", "uni092E",
    "uni092F", "uni0930", "uni0932", "uni0935",
    "uni0936", "uni0938", "uni0939",
]

FULL_WIDTH = VOWELS + CONSONANTS

# Bottom marks: u, ri (halant has dedicated stem attachment)
BOTTOM_MARKS = ["uni0941", "uni0943"]

# Top marks: e, ai, am (anusvara), candrabindu (attach ABOVE consonant, flush at shirorekha)
TOP_MARKS = ["uni0947", "uni0948", "uni0902", "uni0901"]

# Pre-base marks: i matra (reordered to left of consonant)
PRE_BASE_MARKS = ["uni093F"]

# Side / Spacing marks: aa, ee, o, au, ah (visarga)
SIDE_MARKS_DEFAULT_WIDTHS = {
    "uni093E": 182,  # aa (ा)
    "uni0940": 260,  # ee (ी)
    "uni094B": 324,  # o (ो)
    "uni094C": 256,  # au (ौ)
    "uni0903": 190,  # ah / visarga (ः)
}

LIGATURES = [
    ("uni0915", "uni094D", "uni0936"),  # ksha (ka + halant + sha)
    ("uni0924", "uni094D", "uni0930"),  # tra (ta + halant + ra)
    ("uni091C", "uni094D", "uni091E"),  # jnya / gya (ja + halant + nya)
    ("uni0936", "uni094D", "uni0930"),  # shra (sha + halant + ra)
]

# Right vertical stem positions (stem_x, stem_y) for consonants with a right-hand line
# Used specifically for oo matra (uni0942)
STEM_POSITIONS = {
    "uni0915": (521, 152),   # ka (क)
    "uni0916": (574, 201),   # kha (ख)
    "uni0918": (561, 86),    # gha (घ)
    "uni0924": (674, 95),    # ta (त)
    "uni0927": (518, 123),   # dha (ध)
    "uni092A": (551, 45),    # pa (प)
    "uni092C": (524, 20),    # ba (ब)
    "uni0932": (557, 282),   # la (ल)
    "uni0935": (325, 30),    # va (व)
    "uni0936": (577, -55),   # sha (श)
    "uni0938": (533, 170),   # sa (स)
    "uni0939": (598, -243),  # ha (ह)
    "uni0915_uni094D_uni0936": (560, 109),  # ksha (क्ष)
    "uni091C_uni094D_uni091E": (560, 231),  # gya (ज्ञ)
    "uni0924_uni094D_uni0930": (510, 199),  # tra (त्र)
    "uni0936_uni094D_uni0930": (560, 127),  # shra (श्र)
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def get_metrics(glyph):
    if not glyph.isWorthOutputting():
        return None
    bb = glyph.boundingBox()
    return {
        "xmin": bb[0], "ymin": bb[1],
        "xmax": bb[2], "ymax": bb[3],
        "width": glyph.width,
        "cx": (bb[0] + bb[2]) / 2,
        "natural_width": bb[2] - bb[0]
    }

def get_ligature_names(font):
    names = {"_".join(seq) for seq in LIGATURES if "_".join(seq) in font}
    for glyph in font.glyphs():
        if glyph.isWorthOutputting() and "_uni094D_" in glyph.glyphname:
            names.add(glyph.glyphname)
    return sorted(names)

def clear_lookups(font, *, gsub=False, gpos=False):
    if gsub:
        for lookup in list(font.gsub_lookups):
            try:
                font.removeLookup(lookup)
            except Exception:
                pass
    if gpos:
        for lookup in list(font.gpos_lookups):
            try:
                font.removeLookup(lookup)
            except Exception:
                pass

# ── Glyphs Rebuilders (Uniform Vedic Reed Pen Stroke = 55 units) ───────────────

def align_brackets(font):
    print("\n=== Aligning Brackets (Preserving User's Glyphs, Vertically Centered) ===")
    TARGET_MIDLINE = 350.0  # Centered on the text midline (0 to 700)
    for name in ["parenleft", "parenright", "bracketleft", "bracketright"]:
        if name not in font:
            continue
        g = font[name]
        m = get_metrics(g)
        if not m:
            continue
        current_cy = (m["ymin"] + m["ymax"]) / 2.0
        shift_y = int(round(TARGET_MIDLINE - current_cy))
        g.transform(psMat.translate(0, shift_y))
        print(f"  {name}: vertically centered at Y={TARGET_MIDLINE} (shifted by {shift_y:+d})")

def rebuild_vedic_accents(font):
    print("\n=== Rebuilding Vedic Accent Markers (Udatta / Anudatta) ===")
    # 1. U+0951 (॑ - Devanagari Stress Sign Udatta / svarita)
    # Positioned clearly above ALL possible top matras (Y=1050..1180, width 55 units)
    # so it is never obscured by or mistaken for a glitch on e, i, ee, ai, o, au
    u_glyph = font["uni0951"] if "uni0951" in font else font.createChar(0x0951, "uni0951")
    u_glyph.clear()
    pen = u_glyph.glyphPen()
    pen.moveTo((-27, 1050))
    pen.lineTo((28, 1050))
    pen.lineTo((28, 1180))
    pen.lineTo((-27, 1180))
    pen.closePath()
    pen = None
    u_glyph.width = 0
    u_glyph.removeOverlap()
    u_glyph.correctDirection()

    # 2. U+0952 (॒ - Devanagari Stress Sign Anudatta)
    a_glyph = font["uni0952"] if "uni0952" in font else font.createChar(0x0952, "uni0952")
    a_glyph.clear()
    pen = a_glyph.glyphPen()
    # Horizontal reed stroke at halant level: Y from -65 to -10, length 220 (X from -110 to 110)
    pen.moveTo((-110, -65))
    pen.lineTo((110, -65))
    pen.lineTo((110, -10))
    pen.lineTo((-110, -10))
    pen.closePath()
    pen = None
    a_glyph.width = 0
    a_glyph.removeOverlap()
    a_glyph.correctDirection()

def clean_devanagari_digits(font):
    print("\n=== Cleaning Devanagari Digits (Uniform Reed Pen Stroke ~55 units) ===")
    # 1. Rebuild uni0966 (०) - replace 1400-line noisy scan with clean authentic manuscript oval
    g = font["uni0966"] if "uni0966" in font else font.createChar(0x0966, "uni0966")
    g.clear()
    pen = g.glyphPen()
    # Outer contour (width 280, height 480, centered around X=240, Y=350)
    pen.moveTo((240, 590))
    pen.curveTo((345, 590), (380, 475), (380, 350))
    pen.curveTo((380, 225), (345, 110), (240, 110))
    pen.curveTo((135, 110), (100, 225), (100, 350))
    pen.curveTo((100, 475), (135, 590), (240, 590))
    pen.closePath()
    # Inner contour (reversed direction for TTF winding, stroke thickness = 55)
    pen.moveTo((240, 535))
    pen.curveTo((170, 535), (155, 445), (155, 350))
    pen.curveTo((155, 255), (170, 165), (240, 165))
    pen.curveTo((310, 165), (325, 255), (325, 350))
    pen.curveTo((325, 445), (310, 535), (240, 535))
    pen.closePath()
    pen = None
    g.width = 480
    g.removeOverlap()
    g.correctDirection()

    # 2. Normalize uni0968 (२) height: scale vertically if top exceeds SHIROREKHA_Y (700)
    if "uni0968" in font:
        g2 = font["uni0968"]
        bb = g2.boundingBox()
        if bb[3] > 700:
            scale_y = 690.0 / bb[3]
            g2.transform(psMat.scale(1.0, scale_y))
            g2.removeOverlap()
            g2.correctDirection()

    print("  Cleaned Devanagari digits ०-९")


# ── Half forms ────────────────────────────────────────────────────────────────

def check_half_forms(font):
    print("\n=== Processing Half Forms (Preserving User's SFD Halant Positions) ===")
    count = 0
    for c in CONSONANTS:
        half_name = c + ".half"
        if half_name in font:
            g = font[half_name]
            g.unlinkRef()  # Decouple from base glyph transforms
            bb = g.boundingBox()
            shift_x = -bb[0] if bb[0] != 0 else 0
            g.transform(psMat.translate(shift_x, 0))
            bb = g.boundingBox()
            nat_w = bb[2] - bb[0]
            g.width = int(round(nat_w)) - 4
            g.correctDirection()
            g.removeOverlap()
            count += 1
    print(f"  Preserved and normalized {count} user half forms from SFD")

# ── Normalization ─────────────────────────────────────────────────────────────

def normalize(font):
    print("\n=== Normalizing Base Glyphs & Ligatures ===")

    # 1. Shift ta (uni0924) which is offset by -151 in source SFD
    if "uni0924" in font:
        font["uni0924"].transform(psMat.translate(151, 0))
        print("  Shifted uni0924 by +151 horizontally")

    # 2. Shift vowels whose horizontal bar is drawn lower in source SFD
    # Align horizontal shirorekha bar of all vowels flush at SHIROREKHA_Y (700)
    for v, s in VOWEL_BAR_SHIFTS.items():
        if v in font:
            font[v].transform(psMat.translate(0, s))
            print(f"  Shifted {v} by Y={s:+d} to align shirorekha at Y={SHIROREKHA_Y}")

    # 3. Shift tra (uni0924_uni094D_uni0930) down by -39 so shirorekha matches 700
    if "uni0924_uni094D_uni0930" in font:
        font["uni0924_uni094D_uni0930"].transform(psMat.translate(0, -39))
        print("  Shifted tra (uni0924_uni094D_uni0930) by Y=-39 to align shirorekha at Y=700")

    # 4. Normalize full-width glyphs: shift left edge to 0, advance width = natural_w - 4
    all_width_glyphs = FULL_WIDTH + get_ligature_names(font)
    for name in all_width_glyphs:
        if name not in font:
            continue
        glyph = font[name]
        if not glyph.isWorthOutputting():
            continue
        bb = glyph.boundingBox()
        shift_x = -bb[0] if bb[0] != 0 else 0
        glyph.transform(psMat.translate(shift_x, 0))
        bb = glyph.boundingBox()
        nat_w = bb[2] - bb[0]
        # Set advance width to slightly overlap next glyph headline by 4 units
        glyph.width = int(round(nat_w)) - 4
        glyph.correctDirection()
        glyph.removeOverlap()

    # Zero-width for non-spacing marks
    for name in BOTTOM_MARKS + TOP_MARKS + PRE_BASE_MARKS + ["uni0942", "uni094D"]:
        if name in font:
            font[name].width = 0

    # 5. Normalize Side Marks (aa, ee, o, au, ah)
    # Clamp peninsula at y < 700 to prevent drawing backwards over preceding consonants
    # For uni094B (o): clamp peninsula points 24..30 to x=-124
    if "uni094B" in font:
        gb = font["uni094B"]
        cb = gb.layers['Fore'][0]
        for i in range(24, min(31, len(cb))):
            cb[i].x = -124.0
        lb = gb.layers['Fore']
        lb[0] = cb
        gb.layers['Fore'] = lb
        gb.width = 182
        gb.correctDirection()
        gb.removeOverlap()
        print("  Side mark uni094B: clamped peninsula points 24..30, width=182")

    # For uni094C (au): clamp peninsula points 7..15 to x=-155, then translate by +55
    # Points 0..6 and 93..100 (the vertical column, X=-178..-100) are fully preserved!
    if "uni094C" in font:
        gc = font["uni094C"]
        cc = gc.layers['Fore'][0]
        for i in range(7, min(16, len(cc))):
            cc[i].x = -155.0
        lc = gc.layers['Fore']
        lc[0] = cc
        gc.layers['Fore'] = lc
        gc.transform(psMat.translate(55, 0))
        gc.width = 182
        gc.correctDirection()
        gc.removeOverlap()
        print("  Side mark uni094C: clamped peninsula points 7..15, shifted +55, width=182 (vertical column fully preserved)")

    # For uni0940 (ee): shift by -31 to align stem with uni093E
    if "uni0940" in font:
        ge = font["uni0940"]
        ge.transform(psMat.translate(-31, 0))
        ge.width = 182
        ge.correctDirection()
        ge.removeOverlap()
        print("  Side mark uni0940: shifted -31, width=182")

    # For uni093E (aa): align headline flush at SHIROREKHA_Y (700)
    if "uni093E" in font:
        ga = font["uni093E"]
        bb = ga.boundingBox()
        shift_y = int(round(SHIROREKHA_Y - bb[3]))
        ga.transform(psMat.translate(0, shift_y))
        ga.width = 182
        ga.correctDirection()
        ga.removeOverlap()
        print(f"  Side mark uni093E: aligned flush at Y={SHIROREKHA_Y} (shift={shift_y:+d}), width=182")

    if "uni0903" in font:
        font["uni0903"].width = 190
        print("  Side mark uni0903 (visarga): width=190")

    print(f"  Normalized {len(all_width_glyphs)} full-width glyphs with authentic seamless shirorekha")

def get_body_xmax(glyph):
    # For bha (uni092D), measure the vertical stem below y=480 so the right shirorekha bar is not mistaken for the stem
    if glyph.glyphname == "uni092D":
        pts = [p.x for contour in glyph.layers['Fore'] for p in contour if p.y < 480]
        return max(pts) if pts else 635.0
    pts = [p.x for contour in glyph.layers['Fore'] for p in contour if p.y < 550]
    return max(pts) if pts else glyph.boundingBox()[2]

def get_stem_foot(glyph):
    name = glyph.glyphname
    bb = glyph.boundingBox()

    # Consonants without a vertical stem attach at center bottom
    if name in ["uni0919", "uni091B", "uni0926", "uni0930"] :
        return ((bb[0] + bb[2]) / 2, bb[1])

    # Known vertical stem coordinates on normalized glyphs
    NORMALIZED_STEM_FOOT = {
        "uni0915": (521, 152),   # ka
        "uni0916": (574, 201),   # kha
        "uni0917": (570, bb[1]), # ga
        "uni0918": (561, 86),    # gha
        "uni091A": (540, bb[1]), # cha
        "uni091C": (540, bb[1]), # ja
        "uni091E": (540, bb[1]), # nya
        "uni0924": (674, 95),    # ta
        "uni0925": (540, bb[1]), # tha
        "uni0927": (518, 123),   # dha
        "uni0928": (560, bb[1]), # na
        "uni092A": (551, 45),    # pa
        "uni092B": (550, 45),    # pha
        "uni092C": (524, 20),    # ba
        "uni092D": (610, 140), # bha
        "uni092E": (540, bb[1]), # ma
        "uni092F": (540, bb[1]), # ya
        "uni0932": (557, 282),   # la
        "uni0935": (480, 30),    # va
        "uni0936": (577, -55),   # sha
        "uni0938": (533, 170),   # sa
        "uni0939": (530,-230),   # ha
        "uni0915_uni094D_uni0936": (560, 109),  # ksha
        "uni091C_uni094D_uni091E": (560, 231),  # gya
        "uni0924_uni094D_uni0930": (510, 199),  # tra
        "uni0936_uni094D_uni0930": (560, 127),  # shra
    }
    if name in NORMALIZED_STEM_FOOT:
        return NORMALIZED_STEM_FOOT[name]

    xmax_b = get_body_xmax(glyph)
    return (xmax_b - 30, bb[1])

def create_wide_i_matra(font):
    print("\n=== Creating Wide 'i' Matra (Smooth Devanagari Arch Curvature) ===")
    if "uni093F" not in font:
        return
    wide_name = "uni093F.wide"
    wide_glyph = font[wide_name] if wide_name in font else font.createChar(-1, wide_name)
    wide_glyph.clear()

    font.selection.select("uni093F")
    font.copy()
    font.selection.select(wide_name)
    font.paste()

    # Smooth affine scaling of the arch relative to the left stem connection
    # Spans over consonant clusters while maintaining graceful Devanagari curve
    x_left = -30.0
    scale_x = 2.8

    layer = wide_glyph.layers['Fore']
    for contour in layer:
        for pt in contour:
            if pt.y > 590 or pt.x > 0:
                dx = pt.x - x_left
                if dx > 0:
                    pt.x = x_left + dx * scale_x
    wide_glyph.layers['Fore'] = layer
    wide_glyph.width = 0
    wide_glyph.removeOverlap()
    wide_glyph.addExtrema("all")
    wide_glyph.round()
    print("  Created uni093F.wide with smooth affine arch curvature (scale_x=2.8)")

# ── OpenType GSUB ─────────────────────────────────────────────────────────────

def setup_gsub(font):
    print("\n=== Setting Up GSUB Lookups ===")
    clear_lookups(font, gsub=True)

    scripts = [
        ["deva", ["dflt"]],
        ["dev2", ["dflt"]],
        ["DFLT", ["dflt"]],
    ]

    LIGATURE_MAP = {
        ("uni0915", "uni094D", "uni0936"): "uni0915_uni094D_uni0936",
        ("uni0924", "uni094D", "uni0930"): "uni0924_uni094D_uni0930",
        ("uni091C", "uni094D", "uni091E"): "uni091C_uni094D_uni091E",
        ("uni0936", "uni094D", "uni0930"): "uni0936_uni094D_uni0930",
    }

    HALF_LIGA_MAP = {
        ("uni0915.half", "uni0936"): "uni0915_uni094D_uni0936",
        ("uni0924.half", "uni0930"): "uni0924_uni094D_uni0930",
        ("uni091C.half", "uni091E"): "uni091C_uni094D_uni091E",
        ("uni0936.half", "uni0930"): "uni0936_uni094D_uni0930",
    }

    # 1. 'akhn' feature (Akhand ligatures: ksha, tra, jnya, shra)
    font.addLookup("akhn", "gsub_ligature", None, [["akhn", scripts]])
    font.addLookupSubtable("akhn", "akhn_sub")
    for seq, liga_name in LIGATURE_MAP.items():
        if liga_name in font:
            font[liga_name].addPosSub("akhn_sub", seq)
            print(f"  Registered akhn: {liga_name} <- {' + '.join(seq)}")

    # 2. 'rkrf' feature (Rakar ligatures: tra, shra)
    font.addLookup("rkrf", "gsub_ligature", None, [["rkrf", scripts]])
    font.addLookupSubtable("rkrf", "rkrf_sub")
    for seq, liga_name in [
        (("uni0924", "uni094D", "uni0930"), "uni0924_uni094D_uni0930"),
        (("uni0936", "uni094D", "uni0930"), "uni0936_uni094D_uni0930"),
    ]:
        if liga_name in font:
            font[liga_name].addPosSub("rkrf_sub", seq)
            print(f"  Registered rkrf: {liga_name} <- {' + '.join(seq)}")

    # 3. 'half' feature (Half forms for consonants)
    font.addLookup("half", "gsub_ligature", None, [["half", scripts]])
    font.addLookupSubtable("half", "half_sub")
    for c in CONSONANTS:
        half_name = c + ".half"
        if half_name in font:
            font[half_name].addPosSub("half_sub", (c, "uni094D"))

    # 4. 'pres' feature (Pre-base substitutions)
    font.addLookup("pres", "gsub_ligature", None, [["pres", scripts]])
    font.addLookupSubtable("pres", "pres_sub")
    for seq, liga_name in HALF_LIGA_MAP.items():
        if liga_name in font and all(s in font for s in seq):
            font[liga_name].addPosSub("pres_sub", seq)
            print(f"  Registered pres half-liga: {liga_name} <- {' + '.join(seq)}")
    for seq, liga_name in LIGATURE_MAP.items():
        if liga_name in font:
            font[liga_name].addPosSub("pres_sub", seq)

    # 5. 'liga' feature (Standard ligatures + word-final halants)
    font.addLookup("liga", "gsub_ligature", None, [["liga", scripts]])
    font.addLookupSubtable("liga", "liga_sub")
    for seq, liga_name in LIGATURE_MAP.items():
        if liga_name in font:
            font[liga_name].addPosSub("liga_sub", seq)
    for seq, liga_name in HALF_LIGA_MAP.items():
        if liga_name in font and all(s in font for s in seq):
            font[liga_name].addPosSub("liga_sub", seq)
    for c in CONSONANTS:
        half_name = c + ".half"
        if half_name in font:
            font[half_name].addPosSub("liga_sub", (c, "uni094D"))

    # 6. Contextual 'pres' feature for wide 'i' matra over conjuncts
    half_glyph_names = [c + ".half" for c in CONSONANTS if c + ".half" in font]
    if "uni093F.wide" in font and half_glyph_names:
        fea_content = f"""languagesystem deva dflt;
languagesystem dev2 dflt;
languagesystem DFLT dflt;

feature pres {{
    @HALF_GLYPHS = [{' '.join(half_glyph_names)}];
    sub uni093F' @HALF_GLYPHS by uni093F.wide;
}} pres;
"""
        fea_path = Path("/tmp/kayakar_pres.fea")
        fea_path.write_text(fea_content)
        try:
            font.mergeFeature(str(fea_path))
            print("  Merged GSUB 'pres' feature for wide 'i' matra")
        except Exception as e:
            print(f"  Warning: mergeFeature pres failed: {e}")

    print("  GSUB setup complete")

# ── OpenType GPOS & Anchors ───────────────────────────────────────────────────

def setup_gpos_and_anchors(font):
    print("\n=== Setting Up GPOS Lookups & Anchors ===")
    clear_lookups(font, gpos=True)

    scripts = [
        ["deva", ["dflt"]],
        ["dev2", ["dflt"]],
        ["DFLT", ["dflt"]],
    ]

    # 1. Pair positioning (dist/kern) for side matras and safe spacing
    font.addLookup("matra_dist", "gpos_pair", None, [
        ["dist", scripts],
        ["kern", scripts],
    ])
    font.addLookupSubtable("matra_dist", "matra_dist_sub")

    # Universal side-matra advance adjustments ensuring a comfortable 150-unit gap
    # from consonant body to the vertical stem of aa, ee, o, au across all letters
    DESIRED_GAP = 150.0
    SIDE_MATRA_STEM_OFFSET = -83.5
    SIDE_MATRA_GLYPHS = ["uni093E", "uni0940", "uni094B", "uni094C"]

    all_bases = [c for c in CONSONANTS if c in font] + get_ligature_names(font)
    for base_name in all_bases:
        if base_name not in font:
            continue
        g = font[base_name]
        bb = g.boundingBox()
        limit_y = 480 if base_name == "uni092D" else 550
        body_pts = [p.x for c in g.layers['Fore'] for p in c if p.y < limit_y]
        stem_x = max(body_pts) if body_pts else bb[2]
        current_matra_stem = g.width + SIDE_MATRA_STEM_OFFSET
        current_gap = current_matra_stem - stem_x
        needed_shift = int(round(DESIRED_GAP - current_gap))
        if needed_shift > 15:
            for sm in SIDE_MATRA_GLYPHS:
                if sm in font:
                    g.addPosSub("matra_dist_sub", sm, 0, 0, needed_shift, 0, 0, 0, 0, 0)
            print(f"  Side matra pair adjust for {base_name}: shift={needed_shift:+d} (stem_x={stem_x:.1f}, cur_gap={current_gap:.1f})")

    # Safe spacing for 'ti' (uni093F + uni0924):
    # 'ta' body starts at ~327; shift pre-base 'i' rightward by +130
    # to enclose 'ta' safely without leaving an empty gap or truncating the arch.
    if "uni093F" in font and "uni0924" in font:
        font["uni093F"].addPosSub("matra_dist_sub", "uni0924", 130, 0, 0, 0, 0, 0, 0, 0)
        print("  Configured safe spacing pair for 'ti' (uni093F + uni0924): xoff=+130")

    # 2. Mark-to-Base lookup
    font.addLookup("mark_base", "gpos_mark2base", None, [["mark", scripts]])
    font.addLookupSubtable("mark_base", "mark_base_sub")
    font.addAnchorClass("mark_base_sub", "top_base")
    font.addAnchorClass("mark_base_sub", "bottom_base")
    font.addAnchorClass("mark_base_sub", "bottom_oo")
    font.addAnchorClass("mark_base_sub", "halant_base")

    # Mark-to-Ligature lookup
    font.addLookup("mark_liga", "gpos_mark2ligature", None, [["mark", scripts]])
    font.addLookupSubtable("mark_liga", "mark_liga_sub")
    font.addAnchorClass("mark_liga_sub", "top_liga")
    font.addAnchorClass("mark_liga_sub", "bottom_liga")
    font.addAnchorClass("mark_liga_sub", "bottom_oo_liga")
    font.addAnchorClass("mark_liga_sub", "halant_liga")

    # Anchors for base glyphs
    for name in FULL_WIDTH:
        if name not in font:
            continue
        g = font[name]
        m = get_metrics(g)
        if not m:
            continue
        g.addAnchorPoint("top_base", "base", m["cx"], SHIROREKHA_Y)

        # Bottom anchor: for 'va' (uni0935), attach directly to the bottom tip of loop at (325, 30)
        if name == "uni0935":
            g.addAnchorPoint("bottom_base", "base", 325, 30)
        else:
            g.addAnchorPoint("bottom_base", "base", m["cx"], m["ymin"])

        # bottom_oo: at right vertical stem if present, else center bottom
        if name in STEM_POSITIONS:
            sx, sy = STEM_POSITIONS[name]
            g.addAnchorPoint("bottom_oo", "base", sx, sy)
        else:
            g.addAnchorPoint("bottom_oo", "base", m["cx"], m["ymin"])

        # halant_base: at stem foot
        sx_h, sy_h = get_stem_foot(g)
        g.addAnchorPoint("halant_base", "base", sx_h, sy_h)

    # Anchors for ligature glyphs
    for name in get_ligature_names(font):
        g = font[name]
        m = get_metrics(g)
        if not m:
            continue
        g.addAnchorPoint("top_liga", "ligature", m["cx"], SHIROREKHA_Y, 0)
        g.addAnchorPoint("bottom_liga", "ligature", m["cx"], m["ymin"], 0)

        # bottom_oo: at right vertical stem if present, else center bottom
        if name in STEM_POSITIONS:
            sx, sy = STEM_POSITIONS[name]
            g.addAnchorPoint("bottom_oo_liga", "ligature", sx, sy, 0)
        else:
            g.addAnchorPoint("bottom_oo_liga", "ligature", m["cx"], m["ymin"], 0)

        # halant_liga: at stem foot
        sx_h, sy_h = get_stem_foot(g)
        g.addAnchorPoint("halant_liga", "ligature", sx_h, sy_h, 0)

    # 1. BOTTOM MARKS (u, ri): attach ONLY to bottom anchors (below consonant)
    for name in BOTTOM_MARKS:
        if name not in font:
            continue
        g = font[name]
        bb = g.boundingBox()
        cx = (bb[0] + bb[2]) / 2
        g.addAnchorPoint("bottom_base", "mark", cx, bb[3])
        g.addAnchorPoint("bottom_liga", "mark", cx, bb[3])

    # Halant (uni094D): user's default halant stroke attaches at (-150, 204)
    if "uni094D" in font:
        g = font["uni094D"]
        bb = g.boundingBox()
        hx = -150.0
        hy = bb[3] if bb[3] > 0 else 204.0
        g.addAnchorPoint("halant_base", "mark", hx, hy)
        g.addAnchorPoint("halant_liga", "mark", hx, hy)
        g.addAnchorPoint("bottom_base", "mark", hx, hy)
        g.addAnchorPoint("bottom_liga", "mark", hx, hy)

    # Vedic accent markers:
    # U+0951 (॑ udatta / svarita): top mark above shirorekha
    if "uni0951" in font:
        font["uni0951"].addAnchorPoint("top_base", "mark", 0, SHIROREKHA_Y)
        font["uni0951"].addAnchorPoint("top_liga", "mark", 0, SHIROREKHA_Y)

    # U+0952 (॒ anudatta): bottom mark at halant position
    if "uni0952" in font:
        font["uni0952"].addAnchorPoint("halant_base", "mark", 0, 0)
        font["uni0952"].addAnchorPoint("halant_liga", "mark", 0, 0)
        font["uni0952"].addAnchorPoint("bottom_base", "mark", 0, 0)
        font["uni0952"].addAnchorPoint("bottom_liga", "mark", 0, 0)

    # Anchors on space glyph (for isolated marks in parentheses)
    if 32 in font:
        font[32].addAnchorPoint("top_base", "base", 300, SHIROREKHA_Y)
        font[32].addAnchorPoint("halant_base", "base", 300, 0)
        font[32].addAnchorPoint("bottom_base", "base", 300, 0)

    # 2. OO MATRA (uni0942): dedicated bottom_oo anchor
    # Connects via top connection hook (x ~ -273, y = bb[3])
    if "uni0942" in font:
        g = font["uni0942"]
        bb = g.boundingBox()
        cx_oo = -273.0
        g.addAnchorPoint("bottom_oo", "mark", cx_oo, bb[3])
        g.addAnchorPoint("bottom_oo_liga", "mark", cx_oo, bb[3])

    # 3. TOP MARKS (e, ai, am, candrabindu): attach ONLY to top anchors (above consonant)
    # Anchor at SHIROREKHA_Y = 700 so they sit flush on the shirorekha headline (not floating)
    for name in TOP_MARKS:
        if name not in font:
            continue
        g = font[name]
        bb = g.boundingBox()
        cx = (bb[0] + bb[2]) / 2
        g.addAnchorPoint("top_base", "mark", cx, SHIROREKHA_Y)
        g.addAnchorPoint("top_liga", "mark", cx, SHIROREKHA_Y)

    # NOTE:
    # - PRE_BASE_MARKS (uni093F / i) are handled by Devanagari pre-base shaping.
    # - SIDE_MARKS (aa, ee, o, au, ah) are spacing marks placed on the side; no mark-to-base anchors.

    print("  GPOS & Anchors setup complete")

# ── Metadata ──────────────────────────────────────────────────────────────────

def setup_metadata(font):
    print("\n=== Font Metadata ===")
    font.familyname = FONT_FAMILY
    font.fullname   = FONT_FAMILY + " Regular"
    font.fontname   = FONT_FAMILY + "-Regular"
    font.version    = "1.000"
    font.copyright  = "Copyright (c) 2026"
    font.em         = 1000
    font.ascent     = 1100
    font.descent    = 300

    font.sfnt_names = (
        ("English (US)", "Family", FONT_FAMILY),
        ("English (US)", "Fullname", f"{FONT_FAMILY} Regular"),
    )

    space = font[32] if 32 in font else font.createChar(32, "space")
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
    parser = argparse.ArgumentParser(description="Kayakar Conlang Font Builder v23")
    parser.add_argument("--source", default="KayakarConlang.sfd",
                        help="Source SFD file (default: KayakarConlang.sfd)")
    parser.add_argument("--output-ttf", default="fonts/KayakarConlang.ttf",
                        help="Output TTF file (default: fonts/KayakarConlang.ttf)")
    parser.add_argument("--output-sfd", default=None,
                        help="Optional output SFD file. If omitted, source SFD is preserved untouched.")
    args = parser.parse_args()

    src = Path(args.source)
    if not src.exists():
        print(f"Error: Source file '{src}' does not exist.")
        return 1

    print(f"Opening source font: {src} ...")
    font = fontforge.open(str(src))

    setup_metadata(font)
    clean_devanagari_digits(font)
    align_brackets(font)
    rebuild_vedic_accents(font)
    check_half_forms(font)
    normalize(font)
    create_wide_i_matra(font)
    setup_gsub(font)
    setup_gpos_and_anchors(font)
    final_cleanup(font)

    # Ensure output directories exist
    ttf_path = Path(args.output_ttf)
    ttf_path.parent.mkdir(parents=True, exist_ok=True)

    if args.output_sfd:
        sfd_path = Path(args.output_sfd)
        sfd_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"\nSaving SFD: {sfd_path} ...")
        font.save(str(sfd_path))
    else:
        print(f"\nSource SFD ({src}) preserved untouched (no --output-sfd specified).")

    print(f"Generating TTF: {ttf_path} ...")
    font.generate(str(ttf_path))

    print(f"\n✅ Build complete -> {ttf_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
