---
name: pin-factory
description: >-
  Use when you need to create, regenerate or validate vertical Pinterest pins (1500x2250 JPG plus a .txt sidecar with
  title, description, link, board and alt text), extract PDF pages at 300 dpi, or update the pin index. Run the
  existing scripts instead of writing a new one by hand. Never publishes anything.
---
# Pin factory

Scripts live in this folder. Read `config.example.json` first: it holds the rules (title length, boards, allowed link
domains, restricted words, price/promo patterns). Copy it to `config.json` (git-ignored) and adapt it, or pass `--config`.

## Steps
1. `python3 pdf_pages.py PRODUCT.pdf --info` shows page sizes; `-p 1,3 -o DIR` extracts pages at 300 dpi. High-resolution
   photos can be used directly.
2. `python3 pin_factory.py --layouts` lists the layouts: `band`, `closeup`, `collage`.
3. Write a spec JSON starting from `examples/example_spec.json`. The pin number is the last number in the index plus one,
   and every text must differ from the pins already made.
4. `python3 pin_factory.py spec.json --check`, then render a trial with `--out /tmp/trial` and **look at the image**
   (text inside the image is not checked by the scripts).
5. Generate into the real folder. The tool never overwrites existing files unless `--force`. Then run
   `python3 pin_rules.py pins/ --only NN-MM`.
6. Append to the index with `python3 index_append.py spec.json --heading "..." --write` (it only appends).
7. Hand the pins to whoever publishes. **This skill does not publish.**
8. If a new layout is needed more than once, add it as a function in `pin_factory.py` and document it here.

## Rules enforced by the scripts
- Images are 1500x2250. A source that would have to be enlarged is rejected; PDFs are rasterised at 300 dpi.
- Title length within the configured range (default 55-69 characters), at most 3 hashtags, no prices or promo words.
- Boards and link domains must be in the allowed lists; restricted words are blocked on restricted domains.
- No personal data (configurable patterns) and no duplicate titles/descriptions in the folder.

## Try it
```
cd examples
python3 make_demo_pdf.py                   # writes demo_planner.pdf (git-ignored)
python3 ../pin_factory.py example_spec.json --config ../config.example.json --out /tmp/pins
python3 ../pin_rules.py /tmp/pins --config ../config.example.json
```

## Done list
- [ ] `--check` passes with 0 errors
- [ ] the trial image was looked at (text inside the image, not clipped)
- [ ] `pin_rules.py` on the real folder gives 0 errors
- [ ] the index has the new section and nothing was published
