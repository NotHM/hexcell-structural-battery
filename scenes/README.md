# Editing Pitch Scenes in Markdown

Every line spoken by the local Apple Silicon **Kokoro-82M** AI voice pipeline lives here in plain Markdown.

## Files

- **`_meta.md`** — Project title, version, pause timings, speaker voices (`@narrator`, `@engineer`, `@skeptic`), and the pronunciation lexicon table.
- **`01_stop_printing_homes.md` … `06_hardened_pitch.md`** — Main 6-act video scenes, loaded in numeric filename order.
- **`detours/01_*.md` … `06_*.md`** — Interactive Q&A detour clips triggered from the bottom pill bar or 3D hotspots.
- **`reactions/01_*.md` … `03_*.md`** — Automatic narration clips played inside the live SKU Simulator.
- **`index.json`** — Auto-generated manifest for the web app's **Script (.md)** viewer drawer.

## Quick Edit Workflow

1. Edit any `.md` file in this folder.
   - Change spoken wording directly in the paragraph under `## Beat \`<id>\` — @<speaker>`.
   - Add director notes with `> blockquote lines` or `<!-- comments -->` — they are never spoken aloud.
   - Leave `<!-- stage: ... -->` alone to keep the camera/3D pose, or omit it on a brand-new beat to inherit the previous beat's pose automatically.
   - Optional speed override: `## Beat \`act2_b2\` — @engineer (speed: 1.05)`.
2. Run from the repo root:

```bash
./sync_scenes.sh            # Compile + re-voice only edited beats (SHA-256 cached) + verify
./sync_scenes.sh --watch    # Live watch mode: re-voice automatically on save
./sync_scenes.sh --check    # Verify scenes/ and config/story_script.json match
./sync_scenes.sh --strict   # Fail if an edited sentence drops a <!-- cue: word -> ... --> trigger
./sync_scenes.sh --build-web
./sync_scenes.sh --render-mp4
```

> **Note:** After editing text, any `<!-- cue: word -> ... -->` whose word no longer appears prints a clear `file:line` warning and skips gracefully (unless `--strict` is passed).
