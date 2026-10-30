# Defining Custom Consonant Conjuncts in Kayakar Conlang Font

This guide explains how to design, encode, and integrate custom consonant conjuncts (संयुक्ताक्षर / *samyuktakshara*)—such as **'kta'** (`क्त` in *shakti*) and **'ddha'** (`द्ध` in *shuddha*)—into the Kayakar Conlang font.

---

## 1. How Devanagari Conjuncts Work in OpenType

In Devanagari text, when two consonants are joined by a *virama / halant* (U+094D):
$$\text{Consonant}_1 + \text{uni094D} + \text{Consonant}_2 \longrightarrow \text{Conjunct Glyph}$$

For example:
- **kta**: `क` (`uni0915`) + `्` (`uni094D`) + `त` (`uni0924`) $\to$ `uni0915_uni094D_uni0924`
- **ddha**: `द` (`uni0926`) + `्` (`uni094D`) + `ध` (`uni0927`) $\to$ `uni0926_uni094D_uni0927`
- **shra**: `श` (`uni0936`) + `्` (`uni094D`) + `र` (`uni0930`) $\to$ `uni0936_uni094D_uni0930`

Depending on script rules and shaping engines (HarfBuzz, Uniscribe, CoreText), the engine queries OpenType GSUB features in order:
1. `akhn` (*Akhand* ligatures — unbreakable ligatures like ksha, jnya, tra, shra)
2. `rkrf` (*Rakar* forms — consonant + ra)
3. `half` (*Half* forms — first consonant reduced to half form)
4. `pres` (*Pre-base substitutions* — substituting half + base into full conjuncts)
5. `liga` (*Standard ligatures* — general ligature lookup)

The Kayakar build script (`tools/build_kayakar_font_v23.py`) automatically discovers any glyph with `_uni094D_` in its name and hooks it into **all** these features simultaneously (`akhn`, `pres`, and `liga`) across `deva`, `dev2`, and `DFLT`.

---

## 2. Choosing the Conjunct Style

Devanagari conjuncts usually follow one of two design archetypes:

### Type A: Horizontal Ligatures (e.g., 'kta' `क्त`)
- **Structure**: The left consonant (`ka`) transitions into the right consonant (`ta`) horizontally under a continuous, unbroken shirorekha headline.
- **Design Tips**:
  - The left element is often compressed or modified (e.g. the loop of `ka` with its right arm directly fusing into `ta`'s arch).
  - Both share a continuous top headline at $Y = 700$.
  - Target total width: $\sim 850\text{--}950$ units.

### Type B: Vertical Stacking Conjuncts (e.g., 'ddha' `द्ध`, 'tta' `ट्ट`)
- **Structure**: The second consonant (`dha`) is drawn directly underneath the body of the first consonant (`da`).
- **Design Tips**:
  - The upper letter (`da`) sits directly under the shirorekha ($Y = 700 \to 350$).
  - The lower letter (`dha`) hangs below ($Y = 350 \to -100$).
  - Target total width: $\sim 650\text{--}780$ units (matches a single wide consonant).

---

## 3. Method 1: Using the FontForge GUI

If you are editing `KayakarConlang.sfd` visually in FontForge:

1. **Open FontForge**:
   Open `KayakarConlang.sfd`.
2. **Find an Empty Slot**:
   Scroll down to the Private Use Area (PUA) after codepoint `0x110003` (e.g., codepoint `0x110004`, `0x110005`, etc.) or simply create an unencoded glyph (`Encoding` $\to$ `Add Encoding Slots`).
3. **Set the Glyph Name (Crucial!)**:
   - Double-click or right-click the slot $\to$ **Glyph Info...** (or press `Ctrl+I`).
   - Under **Glyph Name**, type the standardized sequence:
     - For **kta**: `uni0915_uni094D_uni0924`
     - For **ddha**: `uni0926_uni094D_uni0927`
     - For **shta**: `uni0937_uni094D_uni091F`
     - For **dva**: `uni0926_uni094D_uni0935`
   - Setting this exact naming pattern enables automatic GSUB and GPOS anchoring by the build script.
4. **Draw the Glyph**:
   - **Shirorekha**: Keep the top horizontal stroke flush at $Y = 700$, thickness $\sim 55\text{--}60$ units.
   - **Stroke Width**: Maintain uniform reed pen stroke ($\sim 50\text{--}60$ units) matching ancient manuscripts.
   - **Metrics**: Set left sidebearing around 25 units. The build script will automatically normalize advances and overlaps.
5. **Add Ligature Substitution (Optional in GUI, build script handles it automatically)**:
   - In **Glyph Info** $\to$ **Ligature**, click `New Ligature`.
   - Set subtable to `akhn_sub` and component sequence to:
     `uni0915 uni094D uni0924` (separated by spaces).
6. **Save**:
   Save as `KayakarConlang.sfd` (`Ctrl+S`).

---

## 4. Method 2: Defining Directly in `KayakarConlang.sfd` (Text Editor)

Since `KayakarConlang.sfd` is plain text, you can paste or composite a conjunct directly:

```sfd
StartChar: uni0915_uni094D_uni0924
Encoding: 1114120 -1 105
Width: 900
Flags: HMW
HStem: 700 60
LayerCount: 2
Fore
SplineSet
<your Bézier contours here>
EndSplineSet
Ligature2: "akhn_sub" uni0915 uni094D uni0924
EndChar
```

### Key SFD Fields:
- `StartChar`: Must follow `uniXXXX_uni094D_uniYYYY`.
- `Encoding`: `<decimal_pua> -1 <glyph_id>`. (e.g., `1114120` is `0x110008`).
- `Width`: Set an initial width; the build script adjusts it automatically.
- `Ligature2`: Links `uniXXXX uni094D uniYYYY` under `akhn_sub`.

---

## 5. How the Build Script Automates Everything

When you run `./build-font.sh`, `tools/build_kayakar_font_v23.py` does the following for your new conjunct:

1. **Auto-Discovery**:
   ```python
   def get_ligature_names(font):
       names = {"_".join(seq) for seq in LIGATURES if "_".join(seq) in font}
       for glyph in font.glyphs():
           if glyph.isWorthOutputting() and "_uni094D_" in glyph.glyphname:
               names.add(glyph.glyphname)
       return sorted(names)
   ```
   Any glyph with `_uni094D_` is automatically included in normalization, metrics, and anchors.

2. **Full GSUB Multi-Script Registration**:
   It registers the sequence in:
   - `akhn` (Akhand ligature)
   - `pres` (Pre-base substitution, both from full 3-glyph sequence and 2-glyph `c1.half + c2`)
   - `liga` (General ligature fallback)
   Across `deva` (Devanagari v1), `dev2` (Devanagari v2), and `DFLT`.

3. **GPOS Anchors & Matras**:
   - Automatically places `top_liga` at $(C_x, 700)$ so `e, ai, am, candrabindu, udatta` sit directly on its shirorekha.
   - Automatically places `bottom_liga` and `halant_liga` at $(C_x, Y_{min})$ so `u, ri, anudatta` connect below.
   - Calculates side matra pair positioning (`matra_dist`) so `aa, ee, o, au` space evenly next to the conjunct's right stem.

---

## 6. Testing Your New Conjunct

Add test words to `tests/essay.typ` or `tests/purna.typ`:
```typst
#text(font: "KayakarConlang")[
  शक्ति (shakti with kta)
  शुद्ध (shuddha with ddha)
]
```

Run `./build-font.sh` to compile and inspect the output PDF.
