# Capstone presentation deck

SE-331 Capstone · DIU · Group 17

**`Agrisense_Capstone_Group17.pptx`** — 12 slides, 16:9, following the required
structure: Introduction, Problem Statement, Motivation, Proposed Solution, Key
Features, Implementation, Business Analysis, Conclusion — plus a title,
architecture, verification and team slide.

## Rebuilding it

```bash
cd docs/presentation
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build_deck.py
```

The deck is generated rather than hand-drawn so it stays in step with the
system: every figure it quotes is one the repository's own test and
verification suites print, and regenerating after a change is one command
rather than an afternoon of moving text boxes.

## Editing it

- **PowerPoint / Keynote / Google Slides** — open the `.pptx` directly.
- **Canva** — Canva imports `.pptx` natively: *Create a design → Import file*.
  Every element stays editable as a Canva object.

Visual language matches the running product — the same near-black ground,
signal green and tabular monospace numerals as the client — so the slides and
the live demo read as one piece of work.
