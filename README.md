# comicpipe

Turn a library of comics into **panel-by-panel** reading files for a phone.

`comicpipe` ingests each book in a library, detects its panels in reading
order, and emits two artifacts per book: an **ACBF** guided-view bundle and a
**CBZ** with one panel per page (which reads in any existing comic reader
today). It handles Western comics, vertical webtoons, and manga, picking a
detection strategy per book.

----

> 🤖 LLM WARNING 🤖
>
> This project was written with LLM (AI) assistance.
>
> 🤖 LLM WARNING 🤖

----

## Install

comicpipe uses [uv](https://docs.astral.sh/uv/) for environment and dependency
management:

```bash
uv sync                     # base + dev tooling (pytest, mypy, ruff) in ./.venv
uv sync --extra gpu         # + the manga lane (Magi); needs an NVIDIA GPU
```

`uv sync` (or the `task setup` wrapper) creates `./.venv` from the committed
`uv.lock`, so every machine resolves the same versions. Run commands with
`uv run <cmd>` (e.g. `uv run comicpipe ...`) or activate `./.venv` directly.

If you only need the runtime and do not use uv, `pip install .` installs the
base lanes (Western + Webtoon) without the dev tooling.

Python 3.12+ is required.

### Western lane needs Kumiko

The Western lane shells out to [Kumiko](https://github.com/njean42/kumiko) for
panel detection. Make it reachable in one of two ways:

```bash
git clone --depth 1 https://github.com/njean42/kumiko.git ~/.cache/comicpipe/kumiko
# or point at an existing clone:
export KUMIKO_DIR=/path/to/kumiko
```

### Manga lane needs a GPU

The manga lane runs [Magi](https://huggingface.co/ragavsachdeva/magi) ("The
Manga Whisperer"), a PyTorch model that detects manga panels **and** their
right-to-left reading order in one pass. Install the `gpu` extra (`uv sync
--extra gpu`) on a machine with an NVIDIA GPU + CUDA; the model weights (~1.5 GB) download from Hugging
Face on first run. Magi returns panels already in right-to-left reading order,
so the manga lane needs no separate reading-order step.

> **License note:** Magi's weights are licensed for **personal, research, and
> non-commercial** use only — fine for a personal library, but check with the
> author for anything else.

## Usage

```bash
comicpipe run <library_dir> [--work .work] [--out out] \
    [--lane western|webtoon|manga] [--threshold 0.6] [--mode human|llm]
```

A *library* is a directory of books. Each book is either a folder of page
images or a single `.cbz` / `.zip` / `.cbr` / `.rar` / `.pdf` / `.epub` file.

| Flag          | Default | Meaning                                                                                                   |
|---------------|---------|-----------------------------------------------------------------------------------------------------------|
| `library`     | —       | Directory of books (positional)                                                                           |
| `--work`      | `.work` | Scratch directory for extracted page images                                                               |
| `--out`       | `out`   | Output directory for manifests, ACBF, and CBZ                                                             |
| `--lane`      | auto    | Force a lane instead of auto-classifying                                                                  |
| `--threshold` | `0.6`   | Confidence below which a page is flagged for review (and a low-confidence Western page escalates to Magi) |
| `--mode`      | `human` | Report style: `human` (full) or `llm` (errors-only)                                                       |

The command processes every book, prints a report, and exits non-zero if any
book failed.

### What you get

For each book, `out/<book_id>/` contains:

- `manifest.json` — the canonical record: pages, panels (polygons), reading
  order, per-panel confidence, and provenance.
- `<book_id>.panels.cbz` — one panel per page, in reading order. Opens in any
  comic reader.
- `<book_id>.acbf.zip` — an ACBF guided-view bundle (panel frames in reading
  order) plus the referenced page images.

### How a book is routed

1. **Ingest** — folders, CBZ/ZIP, CBR/RAR, and PDF are decoded to normalized
   `page_NNNN.ext` images (archive entry names are sanitized at this boundary,
   closing zip-slip / path traversal; macOS `__MACOSX/._*` resource forks are
   skipped). `ComicInfo.xml` is read for classification hints (manga, language)
   and bibliographic metadata (title, author, series, summary, genre) that
   populates the ACBF.
2. **Classify** — a tall aspect ratio → **webtoon**; manga metadata or a
   Japanese language tag → **manga**; otherwise **western**. Override with
   `--lane`.
3. **Detect** — per lane:
   - *western*: an escalation ladder. Kumiko detects panels; on a low-confidence
     page the panels are re-detected with Magi (re-sorted into left-to-right
     reading order); a page that still looks like detector noise (title, splash,
     decorative art) is emitted as a single full-page frame.
   - *webtoon*: the vertical strip is cut at blank gutters; a caption-sized
     sliver (a footnote or "to be continued" line) is folded into the adjacent
     panel rather than emitted as its own thin frame.
   - *manga*: Magi detects panels in right-to-left reading order.
4. **Emit** — the manifest is written once; the CBZ and ACBF are pure functions
   of it.

Runs are **resumable** (a book whose source hash matches an existing manifest
is skipped as `cached`) and **isolated** (a book that fails is reported; the
batch continues).

### The Western escalation ladder

When Kumiko is unsure about a Western page (confidence below `--threshold`),
`comicpipe` does not give up on it:

1. **Re-detect with Magi.** Magi is an ML panel detector (not border-based), so
   it handles borderless/painterly art that Kumiko mis-sizes. Its boxes are
   re-sorted into Western left-to-right, top-to-bottom reading order. This needs
   the `[gpu]` extra; without it the page falls through to step 2.
2. **Collapse to a full-page frame.** A page that still looks like noise — few
   small fragments covering little of the page, the title/splash/decorative
   signature — is emitted as one whole-page frame rather than junk panels. The
   reader simply shows the full page, which is correct for splashes and titles.

A confident Kumiko page is accepted as-is — Kumiko orders panels geometrically
and the ladder trusts that order.

Panel provenance in the manifest records which path a Western page took:
`western` (Kumiko accepted), `magi-western` (re-detected by Magi), or
`full-page` (collapsed to a single frame).

### Validating output

`comicpipe validate <out_dir>` structurally checks an output directory without
re-running detection: every book's ACBF parses and has frames, the
`panels.cbz` crop count matches the manifest, no page is empty, and every
referenced image is present (loose and in the bundle). It prints `error`
findings (and exits non-zero) plus advisory `warning` findings (e.g. unusually
thin frames); warnings alone exit zero. `--mode llm` prints errors only.

```bash
comicpipe validate out            # human report
comicpipe validate out --mode llm # errors only
```

The run report also surfaces, per book, a `panels by provenance` breakdown and
a `detection failures` line naming any pages where Kumiko crashed or timed out —
so a genuine detection failure is visible rather than silently collapsed into a
full-page frame.

## Container

A lean image (~160 MB) covers the **Western and Webtoon** lanes:

```bash
podman build -t comicpipe .
podman run --rm -v "$PWD/library:/library:ro" -v "$PWD/out:/out" \
    comicpipe run /library --out /out
```

> Building inside a rootless / nested container? Add `--isolation=chroot` to
> the `build` (a normal host can omit it).

The image deliberately **excludes** the multi-GB CUDA/Magi stack — run the
**manga lane host-side** on a GPU box with `uv sync --extra gpu`.

## Development

This project uses [Task](https://taskfile.dev):

```bash
task            # list tasks
task setup      # create ./.venv and install all deps (uv sync)
task test       # unit suite (task test MODE=llm for errors-only)
task lint       # mypy --strict
task fmt        # ruff format
task check      # lint + test
task upgrade    # upgrade locked dependency versions (uv lock --upgrade)
task e2e        # Venom end-to-end suite against the CLI
task validate   # structurally validate an output dir (OUT=dir MODE=human|llm)
task clean      # remove caches and .test-output/
```

Every task syncs `./.venv` against `uv.lock` (via `uv sync`) before running, so a
missing or broken environment is created or repaired automatically — you never
have to set it up by hand. `task setup` runs just that step on its own.

Design specs and implementation plans live under `docs/superpowers/`.

## License

comicpipe is licensed under the **GNU Affero General Public License v3.0 or
later** (AGPL-3.0-or-later). The full text is in [`LICENSE`](LICENSE). If you
run a modified comicpipe as a network service, the AGPL requires you to offer
your users the corresponding source.

### Third-party components

comicpipe does **not** bundle the panel detectors — they are installed
separately and run as external programs. Their licenses are independent of
comicpipe's and, in two cases, restrict what you may do:

| Component | How comicpipe uses it | License | What to watch |
|-----------|-----------------------|---------|---------------|
| [Kumiko](https://github.com/njean42/kumiko) (Western lane) | You clone it; comicpipe runs its CLI in a separate process | **AGPL-3.0** | Not bundled or modified here, so no obligation falls on a local run. Redistributing it with comicpipe, or hosting a modified Kumiko, triggers the AGPL — including the network-source clause. |
| [Magi](https://huggingface.co/ragavsachdeva/magi) weights (manga lane) | Downloaded from Hugging Face on first run via `trust_remote_code=True` | **Non-commercial** (personal/research only) | The weights may not be used commercially. `trust_remote_code` also executes code fetched from Hugging Face — review it before trusting it. Gated behind the optional `[gpu]` extra. |
| CBR/RAR backend | `rarfile` shells out to a system extractor | depends on backend | Use **libarchive / `bsdtar`** (BSD). Avoid the proprietary `unrar` if you redistribute. |

Every Python dependency in `pyproject.toml` is permissively licensed (MIT,
BSD-3-Clause, Apache-2.0, ISC, or the PSF/matplotlib license). A fuller
breakdown is in [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
