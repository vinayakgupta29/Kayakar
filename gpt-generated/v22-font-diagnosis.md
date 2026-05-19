# v22 diagnosis

Main builder-side issues found while comparing `tools/build_kayakar_font_v22.py` with `font_forge_new_font.sfd`:

1. `uni0915_uni094D_uni0936` is present in the raw SFD, but `v22` never normalizes conjunct glyphs, so it keeps a raw advance width of `997` instead of joining the `800`-unit grid used for base letters.
2. `v22` only adds base anchors to `FULL_WIDTH`, which covers vowels and consonants but not conjunct glyphs like `uni0915_uni094D_uni0936`.
3. `v22` only recreates a `gpos_mark2base` lookup. After `ka + halant + sha` becomes one ligature glyph, matras and explicit halant need `mark2ligature`, not only `mark2base`.
4. `uni0935` is unusually wide in the raw SFD (`Width: 1030`), so it gets squeezed once during normalization and again when `uni0935.half` is built in `v22`.

That explains the two strongest symptoms:

- `ksha + matra` has no ligature attachment path after GSUB.
- `ksha + halant` has no ligature bottom anchor either.

Candidate outputs written by this run:

- `gpt-generated/build_kayakar_font_v23_candidate.py`
- `gpt-generated/KayakarConlang-v23-candidate.sfd`
- `gpt-generated/KayakarConlang-v23-candidate.ttf`

What the candidate builder changes:

- normalizes conjunct glyphs alongside the regular full-width glyphs
- adds a dedicated `mark2ligature` lookup and ligature anchors
- positions visible halant from the scaled consonant outline instead of scaling the whole half-form composite
- gives `uni0935` a slightly gentler half-form squeeze than the default
