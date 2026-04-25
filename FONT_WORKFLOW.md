# Font workflow

Use `tools/build_kayakar_font.py` as the build step for this font.

It reads `font_forge_new_font.sfd` and writes:

- `font_forge_new_font-built.sfd`
- `font_forge_new_font-built.ttf`

Run it with:

```bash
python3 tools/build_kayakar_font.py
```

What the build script does:

- imports the custom conjunct SVGs from `svgs/kayakar/`
- adds `ksha`, `tra`, and `jnya` GSUB ligatures
- creates visible-halant fallback half forms like `uni0915.half`
- leaves the original raw SFD untouched

Where to add future conjuncts:

Open [tools/build_kayakar_font.py](/home/zoro/Downloads/new lang/tools/build_kayakar_font.py:1) and edit `LIGATURE_SVGS`.

Example:

```python
LIGATURE_SVGS["dda.liga"] = {
    "svg": "svgs/kayakar/dda.svg",
    "components": ("uni0926", "uni094D", "uni0926"),
    "fit_to": ("uni0926", "uni0926"),
}
```

That means:

- draw or trace the conjunct into an SVG
- put the SVG under `svgs/kayakar/`
- add one entry in `LIGATURE_SVGS`
- rebuild

Where to add future custom half forms:

Edit `CUSTOM_HALF_SVGS` in [tools/build_kayakar_font.py](/home/zoro/Downloads/new lang/tools/build_kayakar_font.py:1).

Example:

```python
CUSTOM_HALF_SVGS["uni0926.half"] = "svgs/kayakar/d-half.svg"
```

If a glyph is not listed there, the script makes a fallback half form by taking
the full consonant and adding the visible halant below it.

Useful examples for later:

```python
LIGATURE_SVGS["ddha.liga"] = {
    "svg": "svgs/kayakar/ddha.svg",
    "components": ("uni0926", "uni094D", "uni0927"),
    "fit_to": ("uni0926", "uni0927"),
}

LIGATURE_SVGS["gga.liga"] = {
    "svg": "svgs/kayakar/gga.svg",
    "components": ("uni0917", "uni094D", "uni0917"),
    "fit_to": ("uni0917", "uni0917"),
}
```

Important current assumption:

- `ksha.liga` is mapped from `ka + halant + sha`

That is intentional for this conlang build because the font does not currently
contain `ष`. If you later add `ष`, change that ligature rule to use `uni0937`.
