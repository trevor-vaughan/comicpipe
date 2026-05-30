# Third-party notices

comicpipe is licensed under AGPL-3.0-or-later (see [`LICENSE`](LICENSE)). This
file records the licenses of the components it relies on. It is informational,
not legal advice.

## External programs and models (not bundled)

These are installed separately by the user and invoked as external processes or
downloaded at runtime. comicpipe ships none of their code or weights, so it is
not a derivative work of any of them — but redistributing or hosting them
carries their own obligations.

### Kumiko — AGPL-3.0

- Project: https://github.com/njean42/kumiko
- Used by: the Western detection lane (`src/comicpipe/detect/western.py`),
  located via `src/comicpipe/detect/vendor.py`.
- How: comicpipe runs the `kumiko` CLI in a separate subprocess and reads its
  JSON output. It neither imports Kumiko as a library nor modifies its source.
- Obligations:
  - A local, personal run distributes nothing, so the AGPL imposes nothing.
  - If you redistribute comicpipe together with Kumiko, you convey AGPL
    software and must comply with the AGPL for the Kumiko portion (source
    availability, license text, notices).
  - If you expose a *modified* Kumiko to users over a network, AGPL section 13
    requires you to offer those users the modified Kumiko source.

### Magi ("The Manga Whisperer") — non-commercial weights

- Model: https://huggingface.co/ragavsachdeva/magi
- Used by: the manga lane (`src/comicpipe/detect/magi.py`), gated behind the
  optional `[gpu]` extra.
- How: weights and remote code are downloaded from Hugging Face on first run
  with `AutoModel.from_pretrained(..., trust_remote_code=True)`.
- Obligations / cautions:
  - The Magi weights are licensed for **personal, research, and
    non-commercial** use only. Commercial use requires permission from the
    author.
  - `trust_remote_code=True` executes Python fetched from the model repository.
    Review that code and pin the revision before trusting it in any sensitive
    environment.

### CBR/RAR extraction backend — license depends on choice

- Used by: `src/comicpipe/ingest/cbr.py` via the `rarfile` library, which shells
  out to a system extractor.
- Recommendation: use **libarchive / `bsdtar`** (BSD-licensed). Avoid the
  proprietary `unrar` (non-free license) if you redistribute or want a fully
  open stack.

## Python dependencies (PyPI)

All declared dependencies are permissively licensed. Versions float within the
ranges pinned in `pyproject.toml`; licenses below were read from the installed
package metadata.

### Base (`dependencies`)

| Package | License |
|---------|---------|
| pillow | MIT-CMU (HPND) |
| pypdfium2 | Apache-2.0 OR BSD-3-Clause (PDFium adds bundled third-party notices) |
| rarfile | ISC |
| numpy | BSD-3-Clause (with bundled 0BSD / MIT / Zlib / CC0 components) |

### Development (`dev` extra)

| Package | License |
|---------|---------|
| pytest | MIT |
| mypy | MIT |
| ruff | MIT |

### Manga lane (`gpu` extra)

| Package | License |
|---------|---------|
| torch | BSD-3-Clause |
| transformers | Apache-2.0 |
| einops | MIT |
| shapely | BSD-3-Clause |
| networkx | BSD-3-Clause |
| matplotlib | matplotlib/PSF license (BSD-compatible) |
| scipy | BSD-3-Clause |
| timm | Apache-2.0 |

No dependency in this tree is under a copyleft license (GPL/LGPL/AGPL/MPL). The
only copyleft and usage-restricted components are the external Kumiko program
and the Magi weights described above, neither of which is bundled with
comicpipe.
