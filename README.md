<p align="center"><img src="docs/brand/banner.svg" alt="Corporate Editorial Reports" width="100%"></p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

<p align="center"><a href="https://github.com/Riuryk90"><img src="docs/brand/author.svg" alt="Designed and developed by Wincenth Matthews Muñoz" width="480"></a></p>

<p align="center">
<a href="https://riuryk90.github.io/corporate-editorial-reports/"><b>Website</b></a> ·
<a href="docs/wizard/index.html"><b>Prompt Builder</b></a> ·
<a href="docs/GALLERY.md">Gallery</a> ·
<a href="#5-installation">Installation</a> ·
<a href="docs/PROMPT-LIBRARY.md">Prompt library</a> ·
<a href="docs/CAPABILITIES.md">Capability matrix</a>
</p>

> [!IMPORTANT]
> **Community 1.0.0.** Not reviewed by an independent party: check every report before you use it. The automatic checks of what is written are lexical and **do not guarantee that a report is true**. The project is licensed under [MIT](LICENSE). **The reports are written in Spanish** — it is the only report language the engine supports today. Read [Known limitations](#28-known-limitations) before relying on it.

Corporate Editorial Reports is an Agent Skill that turns **your own data** and a plain-language request into an editorial report on landscape A4 or US Letter (HTML and PDF): executive summary, headlines that reach a conclusion, charts, optional imagery, and figures that are recalculated and traceable. Your AI agent writes and composes; a local Python engine supplies every figure, checks what is written, draws, measures and verifies. **Nothing is ever marked as approved by the software: approval is yours.**

## Contents

| Start | Design | Analysis | Trust | Reference |
|---|---|---|---|---|
| [1 Overview](#1-overview) | [10 Styles](#10-editorial-styles) | [15 Analytics](#15-analytic-intelligence) | [19 Evidence](#19-evidence-calculations-and-traceability) | [24 Advanced](#24-advanced-configuration) |
| [2 Philosophy](#2-philosophy) | [11 Identity](#11-corporate-identity) | [16 Statistics](#16-statistical-intelligence) | [20 Human review](#20-review-correction-and-human-approval) | [27 Troubleshooting](#27-troubleshooting-and-faq) |
| [3 Gallery](#3-gallery) | [12 Length and structure](#12-orientation-length-and-structure) | [17 Narrative](#17-narrative-intelligence) | [25 Quality controls](#25-quality-controls) | [28 Limitations](#28-known-limitations) |
| [4 Features](#4-features) | [13 Covers and back covers](#13-covers-contents-summaries-and-back-covers) | [21 Prompt library](#21-prompt-library) | [26 Privacy](#26-privacy-and-data-handling) | [29 Roadmap](#29-roadmap-and-contributing) |
| [5 Installation](#5-installation) | [14 Charts](#14-charts) | [22 Industries](#22-industry-use-cases) | | [30 Licence and credits](#30-licence-credits-and-methods) |
| [6 Quick start](#6-quick-start) | [18 Imagery](#18-photo-intelligence) | [23 Workflows](#23-end-to-end-workflows) | | |
| [7 Update, uninstall](#7-update-and-uninstall) | | | | |
| [8 Compatibility](#8-tested-compatibility) | | | | |
| [9 Input data](#9-input-formats-and-data-preparation) | | | | |

**How to read status labels in this guide**

| Label | Meaning |
|---|---|
| **Implemented** | Exists in the code and was exercised with synthetic data on the tested setup. |
| **Host-dependent** | Depends on what your AI agent or your machine can do. The Skill cannot guarantee it. |
| **Not verified** | Present or expected, but not tested. Do not assume it works. |
| **Future** | Not implemented. |

---

## 1. Overview

You bring a table of figures — two periods, or a series of many — and say who the report is for and what you want to know. You get:

- `report.html` and `report.pdf`: a landscape report (A4 by default, or US Letter) with cover, executive summary, contents, one question and one conclusion per page, and a method page.
- `review.html`: a self-contained sheet where you accept, correct or exclude every sentence and approve each page and the version.
- An audit trail: `facts.json`, `evidence-map.md`, `quality-report.json`, `acceptance-report.json`.

It is for people who must hand a decision-maker something readable and defensible: management reports, period comparisons, competitive benchmarks, financial statement summaries, operations, sustainability or school board reports.

It is **not** for writing content without data, for approving or certifying anything, or for forecasting what the data cannot support.

## 2. Philosophy

1. **Figures come from the engine, never from prose.** The writer cites `{facts}`; hand-typed numbers are rejected.
2. **Two channels that never mix.** *Calculated* sentences are verified by recomputation. *Interpretive* sentences (readings, implications, hypotheses, recommendations) stay visibly marked as pending review, and never become "verified".
3. **Abstain rather than overstate.** Without enough data — or without a human declaration where a method needs one — the report describes and does not infer.
4. **Editorial, not decorative.** One question, one conclusion and one exhibit per page. A page without a picture beats an irrelevant picture.
5. **A person decides.** Passing every automatic check means *ready for review*, not *approved* and not *true*.

## 3. Gallery

All images below were generated by this Skill from **synthetic data** about fictitious organisations. The pictures on covers are **abstract illustrations drawn by a script**, not photographs. Regenerate them with `python -I -B -X utf8 docs/gallery/build_gallery.py`.

<table>
<tr>
<td width="33%"><img src="docs/gallery/img/cover-image.jpg" alt="Full-bleed cover with an abstract illustration"></td>
<td width="33%"><img src="docs/gallery/img/summary.png" alt="Executive summary page"></td>
<td width="33%"><img src="docs/gallery/img/positions.png" alt="Competitive position table"></td>
</tr>
<tr>
<td><img src="docs/gallery/img/series-overview.png" alt="Small multiples of a quarterly series"></td>
<td><img src="docs/gallery/img/statement-mix.png" alt="Balance sheet composition"></td>
<td><img src="docs/gallery/img/identity-back.jpg" alt="Back cover with a fictitious logo and method notes"></td>
</tr>
</table>

**[See the full gallery →](docs/GALLERY.md)** — the three styles side by side, covers with and without imagery, charts, tables, corporate identity and six industries.

## 4. Features

| Area | What it does | Status |
|---|---|---|
| Intake | TXT, CSV, XLSX, DOCX, JSON; financial statements with account codes | Implemented |
| Intake of PDF, images or narrative text | The agent transcribes them into a table anchored line by line to the original; you confirm it | Host-dependent |
| Recalculation | Changes, rankings, shares, ratios, compositions, with exact decimal arithmetic | Implemented |
| Series analysis | Trend, streaks, unusual changes, seasonality, conditional projections, relations | Implemented, with requirements ([§16](#16-statistical-intelligence)) |
| Narrative control | Rejects unbacked causes, trends, comparisons and hand-typed figures | Implemented (lexical rules) |
| Layout | A4 (default) or US Letter, landscape, measured in a real browser, automatic composition choice | Implemented |
| Charts | 15 chart types drawn as inline SVG | Implemented |
| Imagery | Selection from **your** image catalogue by concept, resolution and crop | Implemented; relevance is yours to judge |
| Identity | Organisation name, colours, PNG or restricted SVG logo, fonts from a catalogue | Implemented |
| Review | Text, page and version approval with fingerprints; differential re-review | Implemented |
| Quality inspection | Overlaps, contrast, gaps, chart fidelity, PDF page and text checks | Implemented, partial coverage |
| Portrait, A3, other report languages | — | Future |

### Report types

| Report type | What it needs | Status | Example |
|---|---|---|---|
| Competitive benchmark | Several entities (up to 10), two periods | Implemented | [PDF](docs/downloads/benchmark.pdf) |
| Period-over-period | One organisation, two periods | Implemented | — |
| Financial statement review | Statements with account codes; you confirm the suggested hierarchy | Implemented | [PDF](docs/downloads/estado-financiero.pdf) |
| Evolution and time series | Three or more periods (up to 120); statistics need more | Implemented, with requirements | [PDF](docs/downloads/serie-trimestral.pdf) |
| Report from a PDF or scan | The agent transcribes with file and line; you confirm | Host-dependent | — |
| Planning draft | Data and request, no narrative | Implemented; cannot be approved | — |

## 5. Installation

**Requirements:** Python 3.12 or later, standard library only. Microsoft Edge for PDF output, fit measurement and checking that charts are actually visible; without that check a report can be reviewed but not approved. [Pillow](https://pypi.org/project/pillow/) is optional (resizes and crops images). No other dependencies, no accounts, no paid services.

Use the release ZIP (`corporate-editorial-reports.zip`), or build it from a local copy of this repository. What changed: [release notes](docs/RELEASE-NOTES-1.0.0.md).

**claude.ai:** turn on code execution in the settings, then upload the ZIP, unopened, under **Customize > Skills** (or **Plugins > Add > Upload plugin**, depending on your interface). Tested once: it worked, with the PDF printed by the Chromium available there (a report without photographs). It can also be installed as a plugin: **Plugins > Add > Add marketplace** with this repository URL; in Claude Code, `claude plugin marketplace add Riuryk90/corporate-editorial-reports` and `claude plugin install corporate-editorial-reports@riuryk90-tools`.

**Step 1 — build the package**

```powershell
python -I -B -X utf8 packaging/build_package.py --out build --zip
```

**Step 2 — install it into your agent's Skill folder** (the destination must not exist or be empty)

```powershell
python -I -B -X utf8 build/corporate-editorial-reports/install.py "C:\work\my-reports\.claude\skills\corporate-editorial-reports" --selftest
```

`--selftest` runs the packaged tests (several minutes) and can be omitted. The installer only copies files, verifies `MANIFEST.sha256` and runs a diagnosis: it changes no global configuration, environment variable, registry key or PATH.

**Step 3 — check the installation**

```powershell
python -I -B -X utf8 "C:\work\my-reports\.claude\skills\corporate-editorial-reports\scripts\cer.py" diagnose
```

Each line reads `PASS`, `FAIL`, `BLOCKED`, `NOT TESTED` or `N/A`. `BLOCKED` on Edge or on measurement means those controls will **not** run: read every page yourself.

**Claude Code** loads Skills found in `.claude/skills/` of the folder you work in (project Skill) or in your user folder (personal Skill). Automatic activation by Claude Code is **not verified** yet: if it does not trigger, ask for it by name. Other agent hosts: **not verified**.

If someone sends you a ZIP, compare its SHA-256 with the one they publish through a separate channel **before** running the installer inside it:

```powershell
Get-FileHash -Algorithm SHA256 corporate-editorial-reports.zip
```

From a copy of this repository you can also check the ZIP's entries, manifest and contents against the sources, without running anything inside it:

```powershell
python -I -B -X utf8 packaging/verify_package.py corporate-editorial-reports.zip --sha256 PUBLISHED_HASH --source
```

## 6. Quick start

1. Make an empty working folder and put your data file in it. Never work inside the Skill folder.
2. Open your agent in that folder.
3. Ask in your own words:

> Using `data.csv`, prepare a report in Spanish for management, eight content pages, with cover and contents. I want to know how the portfolio evolved and what deserves attention.

4. The agent asks only what it cannot decide: who issues the report, missing units, whether "higher is better", conflicting figures.
5. Open `review.html`, filter by *pending items that need attention*, and accept, request a correction or exclude each text. Review each page, then record approval of the version if everything is right.
6. Export `decisiones.json` and give it back to the agent. Decisions on unchanged content are kept.

**Try it without your own data** using a packaged synthetic example, from any empty folder:

```powershell
$skill = "C:\work\my-reports\.claude\skills\corporate-editorial-reports"
python -I -B -X utf8 "$skill\scripts\cer.py" report --request "$skill\examples\serie-trimestral\solicitud.txt" --data "$skill\examples\serie-trimestral\datos.txt" --plan "$skill\examples\serie-trimestral\plan.json" --out demo --pdf
```

No coding and no JSON knowledge is needed for the normal route: the agent handles the files.

## 7. Update and uninstall

- **Update:** build the new package, delete the installed `corporate-editorial-reports` folder, and install again. The installer refuses a non-empty destination (exit 3) so it never overwrites silently. Reports and decision files live in your working folder and are not touched.
- **Uninstall:** delete the installed folder. Nothing else was changed on your system.
- A report can be re-verified with `verify` only using the same engine version that produced it. Keep the package ZIP next to reports you may need to reproduce.

## 8. Tested compatibility

Only what was executed on the development machine. `NOT TESTED` does not mean it works.

| Element | Status |
|---|---|
| Windows 11 | PASS |
| Python 3.12.3 with Pillow 10.3.0 | PASS — repository suite (1562 tests, 2 skipped) |
| Python 3.14.3 without Pillow | PASS — 1562 tests, 18 skipped |
| Microsoft Edge 159 (PDF, measurement, preview) | PASS on this machine; check yours with `diagnose` |
| Paths with spaces, accents, `#`, `%` | PASS |
| macOS, Linux outside claude.ai, other Python versions and browsers | NOT TESTED |
| Automatic activation in Claude Code | NOT TESTED |
| Upload and run on claude.ai | PASS — one run (Linux, Python 3.13.18, Chromium), no photographs |
| Codex and other Skill hosts | NOT TESTED |
| PDF readers other than Edge and the Windows rasteriser | NOT TESTED |
| Accessibility (WCAG, PDF/UA) | NOT TESTED |

The full suite ran before the last localised fix (CER-11-11); after it, only the affected tests were repeated. Details: [skill/references/COMPATIBILITY.md](skill/references/COMPATIBILITY.md) (Spanish).

## 9. Input formats and data preparation

| Format | How it is read |
|---|---|
| TXT | Directly |
| CSV | `,` `;` tab or `\|`; decimal comma or point, not mixed in one file |
| XLSX | Cell values sheet by sheet; percent-formatted cells as %. **No formula recalculation, merged cells or charts** |
| DOCX | Paragraphs and simple tables |
| JSON | `{"fuente", "entidad_foco", "records": [{"entidad","indicador","unidad","periodo","valor","mejor"}]}` |
| PDF, images, narrative | Not read by the engine: transcribed by the agent with file and line for every figure, then confirmed by you |

**Recommended layout** (works in TXT, CSV, XLSX and DOCX). The keywords are in Spanish:

```
Período: 2025
Fuente: Annual table 2025
Entidad foco: Example Bank
Indicador | Unidad | Example Bank | Other Bank | Mejor
ROE | % | 12,1 | 13,4 | mayor
```

Also accepted: `Indicador | Unidad | 2025 | 2026` and the long form `Entidad | Indicador | Unidad | Período | Valor`.

**Prepare your data**

- Give a **unit** for every figure; write `mayor` or `menor` under `Mejor` only when a direction is truly better. Blank means no judgement.
- Use comparable periods: all years, or all half-years, quarters or months.
- Do not pre-fill gaps with zeros: missing periods are reported and never interpolated.
- If you or your agent filter, group or convert a file beforehand, that transformation was **not** checked by the Skill. Keep a note of it (source file and hash, range, rules, control totals).

Limits: up to 20 files of 1 MiB, 2 000 observations, 10 entities, 120 periods. Full reference: [DATA-FORMATS.md](skill/references/DATA-FORMATS.md) and [STATEMENTS.md](skill/references/STATEMENTS.md) (Spanish).

## 10. Editorial styles

Three chart languages over the same figures. `premium` is the default of the Skill.

| Style | Character | Ask for it with |
|---|---|---|
| **Premium** (default) | Change shown as coloured labels, median of the entities shown, largest change annotated | nothing, or "gráficos premium" |
| **Editorial** | Institutional and sober | "gráficos sobrios" or "gráficos editoriales" |
| **Classic** | The original engine's forms, hollow and solid bars | "gráficos clásicos" or `--chart-style classic` |

| Classic | Editorial | Premium |
|---|---|---|
| ![Classic](docs/gallery/img/style-classic.png) | ![Editorial](docs/gallery/img/style-editorial.png) | ![Premium](docs/gallery/img/style-premium.png) |

## 11. Corporate identity

Give a small profile and a logo file; the report uses them. Without a profile, the organisation name appears as a typographic mark.

```json
{"identity_version": "0.1",
 "organization": {"name": "Example Organisation"},
 "logo": {"path": "logo.svg", "alt": "Example Organisation"},
 "colors": {"primary": "#0d3352", "secondary": "#3f6b8a", "accent": "#b4752b"},
 "brand": {"treatment": "restrained"}}
```

- **Logo:** PNG up to 512 KiB or a restricted SVG up to 128 KiB (shapes and gradients only: no scripts, text, external references or style sheets), aspect ratio no wider than 10:1. It keeps its proportions.
- **Where the logo appears:** cover and, when there is one, back cover. A logo on every page is **not** supported.
- **Colours:** primary, secondary, accent. Semantic colours (favourable, unfavourable) are not replaced. Low contrast falls back to a safe colour with a warning.
- **Fonts:** only families of the built-in catalogue (Noto, DejaVu, Liberation, Carlito, Caladea), and only if installed on your machine. No font file is distributed.
- **Accessibility** of a colour combination is not certified.

Ask your agent to apply your brand manual by giving it the values; only `restrained` treatment was checked for this report route. Full contract: [docs/CORPORATE_IDENTITY.md](docs/CORPORATE_IDENTITY.md) (Spanish).

## 12. Orientation, length and structure

| Option | Supported |
|---|---|
| Orientation | **Landscape only** |
| Page size | **A4** (default) or **US Letter** — ask for it in the request or pass `--page-size`; changing it rebuilds the pages and needs a new approval |
| Length | 1 to 16 content pages (cover, summary, contents and back cover are extra) |
| Cover, contents, back cover | Each can be included or omitted |
| Executive summary | Optional; on its own page or sharing with contents |
| Recommendations | As sentences, or a closing decisions page |

If your data only supports seven pages and you asked for ten, you get seven and are told why. Very short lengths with many indicators leave questions out, and the list of what did not fit is reported.

## 13. Covers, contents, summaries and back covers

| Part | Variants |
|---|---|
| Cover | `full` (full-bleed image), `split` (half-page image), `type` (typography only) |
| Executive summary | Thesis, up to four key figures, up to four sentences |
| Contents | Repeats each page's conclusion, so it reads as the argument |
| Back cover | `panel` (image with method panel) or `light` (method only). Always states scope, periods, sources and what was not verified |

<table>
<tr>
<td width="33%"><img src="docs/gallery/img/cover-type.png" alt="Typographic cover"></td>
<td width="33%"><img src="docs/gallery/img/cover-split.jpg" alt="Split cover"></td>
<td width="33%"><img src="docs/gallery/img/contents.png" alt="Contents page"></td>
</tr>
</table>

## 14. Charts

| Question it answers | Chart |
|---|---|
| Who is where, before and after | `ranking`, `dumbbell`, `slope`, `gaps` |
| What changed | `changes`, `columns` |
| What a total is made of | `bridge` (needs a declared composition that adds up), `share` |
| Exact figures | `table`, `positions` |
| Two indicators across entities | `scatter` (four or more entities; does not suggest causality) |
| Over time (three periods or more) | `series`, `forecast`, `scenario`, `sparks` |

Bars start at zero. Dot and slope charts may use a bounded scale and say so. Charts are checked against the figures of their own document, not against your source. Selection criteria: [PLAN.md](skill/references/PLAN.md) (Spanish).

## 15. Analytic intelligence

The engine proposes **candidates** — largest changes, gaps, outliers, costs growing faster than volume, mix shifts, incompatible bases, duplicated or incomplete universes — each with its caveats. The agent must resolve or declare them; they are not conclusions.

Calculated claims available: values, changes, judgements against your "better" rule, comparisons of change and level, gaps, ranks, extremes, largest change, shares, counts and arithmetic ratios. No normative indicator (ROE, ROA, efficiency ratio, market share) is computed or implied. No cause is ever "verified".

## 16. Statistical intelligence

Available with three periods or more. Each operation abstains when its requirements are not met.

| Operation | Needs | What it never claims |
|---|---|---|
| Cumulative change, compound annual rate, year on year | the periods involved; positive values for rates | — |
| Trend (least squares) | 5+ periods | a p-value, unless **you** declared independence, no serial dependence was detected and there are 50+ periods (not available beyond 60 periods without repeated values) |
| Unusual changes (modified z with MAD) | 8+ changes | that they are errors |
| Seasonality | 3+ complete years | stability in the future |
| Reference projection, scenarios | 8+ periods | prediction intervals or probabilities |
| Relation (Pearson, Spearman) | 8+ pairs | p-values or causality; it says when one step drives the result |
| Proportions and their difference | counts in the same unit | intervals or significance without your declaration that the cases are independent |
| Volume × price decomposition | a declared identity that reconciles under the declared units (write scales out: `M$`, `MUSD` and `$` are not interpreted) | a power of ten inferred from the figures |

**The declaration.** The engine cannot check independence. `review.html` asks you for population, unit of observation and source; only then is inference added, and that sentence returns to pending review. Declaring it does not make it true. **Your agent must never fill it in.**

Not available: regression with several variables, ARIMA-type models, mean tests or ANOVA as report operations. Reference: [STATISTICS.md](skill/references/STATISTICS.md) (Spanish).

## 17. Narrative intelligence

The agent writes a thesis, one question and one conclusion per page, and labelled sentences: calculated fact, reading, strength, weakness, implication, hypothesis, recommendation, to investigate. The engine refuses, in their direct forms:

- hand-typed figures and proportions in words;
- causes outside a hypothesis, and trends or future statements without a verified trend claim;
- a direction, judgement or leadership that contradicts the data;
- metrics, targets or comparators that do not exist;
- false comparisons and superlatives.

These rules are **lexical**: a false sentence phrased differently can pass. That is why every interpretive sentence is marked and needs you. The request can name the audience; depth and vocabulary change, figures and certainty do not.

## 18. Photo intelligence

- Uses **only images you provide**, from a catalogue the agent builds and annotates.
- Chooses by concept and subject; never picks images **tagged** as showing minors (it cannot detect them: tag them), rejects images under 150 ppi after cropping, with the subject cut off, repeated or near-duplicated, or corporate clichés without direct relation.
- Reports the resolution actually embedded, what was discarded and why, and whether your photo preference was met.
- Preferences: `institucional` (cover, contents, back cover), `premium` (most pages), `visual` (all pages that admit it). None is a quota.
- Image search or generation by your agent is **host-dependent** and only if you ask for it and confirm the rights.

Rights are **declared by you, not verified**. Reports embed the images: share them only if you may.

## 19. Evidence, calculations and traceability

Source → datum → calculation → sentence. Every figure is anchored to a file and line; calculations keep their operands; calculation notes are printed under the page when a sentence is not enough (coefficients, steps used, the step the result depends on). `evidence-map.md` lists, for each sentence, what supports it, what contradicts it and whether the bases are compatible; incompatible evidence stops the build.

Traceability is **not** verification: the engine checks arithmetic and references, never whether your source is true. SHA-256 fingerprints detect changes; they do not prove authorship.

## 20. Review, correction and human approval

Three levels, and approval needs all three:

1. **Text** — bound to the sentence, its evidence, method, assumptions and limits.
2. **Page** — bound to everything visible on it.
3. **Version** — bound to the whole document.

If the issuing organisation is not one of the analysed entities, a person also has to confirm it. Approval is refused when the browser could not confirm that the charts are visible. Change anything visible and the affected approval expires; only what changed is asked again. `decisiones.json` records a decision; it is **not a signature** and authenticates nobody. A report without your decisions is a draft, and the software never writes them.

## 21. Prompt library

More than 40 ready-to-copy prompts — beginners, editorial design, identity, financial, period comparison, time series, statistics, data quality, executive narrative, imagery, review, advanced and industry cases — each with objective, data needed, expected result, options and limits: **[docs/PROMPT-LIBRARY.md](docs/PROMPT-LIBRARY.md)**.

Prefer a guided form? Open **[the Prompt Builder](docs/wizard/index.html)** locally in a browser. It runs offline, sends nothing anywhere and produces a prompt you paste into your agent.

## 22. Industry use cases

| Industry | Typical question | Synthetic example |
|---|---|---|
| Banking and finance | Where did we gain and lose ground against peers? | [banking-peers](examples/gallery/banking-peers) |
| Accounting and cooperatives | How did the balance sheet change? | `estado-financiero` (packaged) |
| Tourism and hospitality | Are direct bookings working? Should we raise rates? | [tourism-hostels](examples/gallery/tourism-hostels) |
| Logistics and transport | Why did cost rise? Is the new fleet paying off? | [logistics-operations](examples/gallery/logistics-operations) |
| Technology | Did the migration coincide with fewer incidents? | [it-infrastructure](examples/gallery/it-infrastructure) |
| Sustainability | Are we producing more cleanly? | [sustainability-food](examples/gallery/sustainability-food) |
| Education | Why did withdrawals rise and what to focus on? | [education-school](examples/gallery/education-school) |

Also suited, with your own data: property administration, retail, human resources, project management. Those have no packaged example.

## 23. End-to-end workflows

**Normal report (agent writes).** request → `inspect` → questions → `facts` → plan → `report --pdf` → `preview` and fix (up to three cycles) → `verify` → you review → rebuild with your decisions.

**Correction round.** You request changes in `review.html` → export → the agent reads *every* comment, edits the plan and rebuilds with `--approvals decisiones.json --review-notes notes.json`; unchanged items keep their decision.

**From PDF or scans.** The agent transcribes to a table with file and line → **you confirm the table** → `--originals` enforces that each figure appears on its line.

**Quick look, no writing.** `report` without `--plan` produces a planning draft. It has no review sheet and **cannot be approved**.

## 24. Advanced configuration

```powershell
python <skill>/scripts/cer.py diagnose
python <skill>/scripts/cer.py inspect --data a.txt b.txt
python <skill>/scripts/cer.py catalog PHOTO_FOLDER --out catalog.json
python <skill>/scripts/cer.py facts   --request request.txt --data a.txt b.txt --out work
python <skill>/scripts/cer.py report  --request request.txt --data a.txt b.txt --plan plan.json --out out --pdf
python <skill>/scripts/cer.py preview out
python <skill>/scripts/cer.py verify  --request request.txt --data a.txt b.txt --plan plan.json --out out
```

Useful options of `report`: `--brief brief.json` (instead of `--request`), `--pages N`, `--organization "Name"`, `--identity profile.json`, `--photos catalog.json`, `--photography institucional|premium|visual`, `--chart-style classic|editorial|premium`, `--originals doc.txt`, `--approvals decisiones.json`, `--review-notes notes.json`, `--draft`.

Exit codes of `report`: `0` ready for review (**not approval**) · `1` information missing or plan to fix · `2` invalid input · `3` read/write error · `4` internal defect.

Plan, brief and catalogue formats: [PLAN.md](skill/references/PLAN.md), [BRIEF.md](skill/references/BRIEF.md), [PHOTOS-IDENTITY.md](skill/references/PHOTOS-IDENTITY.md) (Spanish). The internal `report-input` contract and validator are documented in [docs/CONTRACT.md](docs/CONTRACT.md).

## 25. Quality controls

| Control | What it does |
|---|---|
| Plan rules | Rejects unbacked prose before anything is drawn |
| Evidence compatibility | Blocks mixed periods, denominators, scopes or methods |
| Fit measurement | Prints and measures pages; a page that overflows fails |
| Chart fidelity | Checks marks, order, line paths and labels against the document's figures |
| Photo contrast | `PASS`/`FAIL` only with measured text; otherwise `N/A` or `NOT TESTED` |
| PDF checks | Page count and size, digits per page, embedded image resolution |
| Editorial inspection | `quality-report.json`: overlaps, unlabelled signs, gaps, repetition |
| `quality_diff.py`, `style.py` | Compare two versions for lost figures, sources, warnings or changed meaning |

A control that could not run says `NOT TESTED`; it is never reported as passed. Some of those do **not** block approval by themselves — look at every page; the chart visibility check does. No score measures taste or relevance.

## 26. Privacy and data handling

- The engine runs locally; its code opens no network connections.
- **That does not make the whole solution private.** Your AI agent and its provider receive whatever the agent reads or writes. Do not give it data you may not share with that provider.
- Microsoft Edge runs headless with a temporary profile; its own network behaviour is not controlled by the Skill.
- `report.html` and `report.pdf` embed the images and logo used.
- The Prompt Builder runs entirely in your browser and stores nothing.

Details: [PRIVACY.md](skill/references/PRIVACY.md) (Spanish).

## 27. Troubleshooting and FAQ

| Symptom | Likely cause | What to do |
|---|---|---|
| `BLOCKED` on Edge | no local browser | HTML still works; no PDF or fit measurement — check each page |
| `FAIL` on manifest | altered or added files | reinstall into an empty folder |
| Exit 1 with `questions_for_user` | missing entity, unit or direction | answer and rebuild |
| Exit 1 with `plan_errors` | the text claims something that cannot be checked | fix the plan; never edit the HTML |
| `FIT-MEASURED` | something does not fit | shorten, drop an exhibit or image |
| Operation reported `insuficiente` | the series does not meet its requirements | read the reason in `facts.json` |
| Accents look wrong in the console | console not UTF-8 | run `python -X utf8` |

**Can the report be in English?** Not yet. Rules, layout texts and checks are Spanish. You can write your request in English to your agent; the report comes out in Spanish.

**Does it approve reports?** Never.

**The Skill does not start on its own.** Ask for it by name; automatic activation is not verified.

**My data are real. Will the cover say "synthetic"?** Only if your request states the data are synthetic or fictitious. A direct denial is recognised; check the cover anyway.

**Can I edit the HTML?** Don't: change the plan and rebuild, otherwise verification fails and approvals expire.

**Letter, portrait or A3?** US Letter landscape is supported (`--page-size letter`). Portrait and A3 are not: an A4 portrait prototype passed the automatic checks but did not reach the required editorial quality, so it stays disabled.

**Why no p-value?** Because nobody declared that the observations are independent, dependence was detected, or the series has fewer than 50 periods.

More: [TROUBLESHOOTING.md](skill/references/TROUBLESHOOTING.md) (Spanish).

## 28. Known limitations

- No independent validation; editorial quality is for you to judge.
- Spanish only; landscape A4 or US Letter only; at most 16 content pages and 10 entities.
- Tested on one machine only (Windows 11, Edge 159).
- Text rules are lexical: **false prose can still reach "ready for review"**. In a blind test, **25 of 60 new false sentences were not rejected**; every free sentence is therefore marked ◇ as unverified, before and after approval. Only calculated claims are verified; read every other sentence against your data.
- The engine does not verify your sources, causes or relevance.
- Complex spreadsheets (formulas, merged cells, several tables per sheet) are not interpreted.
- The automatic review does not judge taste, the relevance of an image or the clarity of a headline.
- Accessibility of HTML and PDF is not evaluated.
- Decision files are not signed.

Full list: [LIMITATIONS.md](skill/references/LIMITATIONS.md) (Spanish).

## 29. Roadmap and contributing

Pending work, with state, priority and dependencies: **[ROADMAP.md](ROADMAP.md#backlog)**. Nothing listed there is available today.

| | Community | Professional |
|---|---|---|
| State | 1.0.0, this repository | Not implemented; it does not exist |
| Price and licence | Free, MIT | Commercial, to be defined |
| Scope | The full capabilities described here, with no mandatory remote dependency | Not defined |

The repository does **not** accept external contributions yet ([CONTRIBUTING.md](CONTRIBUTING.md), Spanish). Security policy: [SECURITY.md](SECURITY.md). The website is built from `docs/`; see [docs/PUBLISHING.md](docs/PUBLISHING.md).

## 30. Licence, credits and methods

**Designed and developed by Wincenth Matthews Muñoz** ([Riuryk90](https://github.com/Riuryk90)).

**MIT License**, copyright (c) 2026 Wincenth Matthews Muñoz (Riuryk90): see [LICENSE](LICENSE). No warranty. The licence does not cover fonts, photographs, logos or the data you supply; see [skill/NOTICE.md](skill/NOTICE.md).

- No third-party code, text or assets are bundled. Python, Microsoft Edge and Pillow are yours; reports embed the fonts installed on your machine, whose licences you should check before distributing.
- Statistical methods are standard: least squares, Mann–Kendall, modified z-score with MAD, Pearson, Spearman, Fisher's exact test, Newcombe intervals. Tests use published NIST reference values; NIST does not certify or endorse this project.
- Parts of the project were written with the help of AI agents.
