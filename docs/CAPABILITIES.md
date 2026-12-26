# Capability matrix: documented against real

**English** · [Español](CAPABILITIES.es.md) · [Back to the README](../README.md)

What the documentation and the Prompt Builder say, next to what was found in the code on 2026-12-26. The evidence column points to the test or reference that supports the status; a test proves behaviour on the synthetic cases it contains, not on your data. Version: **Community 1.0.0**, not independently validated.

## Statuses

- **Implemented**: present in the engine and exercised by automated tests or generated examples.
- **Host-dependent**: needs something outside the engine (the AI agent, Microsoft Edge, fonts).
- **Unverified**: may work; nobody has checked it here.
- **Not supported**: not available. Listed so that it is not assumed.

## Limits in numbers

1–16 content pages; up to 10 organisations or units and 120 periods; up to 20 data files of 1024 KiB; logo PNG up to 512 KiB or SVG up to 128 KiB, at most 10:1.

## Language

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| Report written in Spanish | Implemented | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | Offered |
| Report in any other language | Not supported | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | Shown as not supported |

## Input data

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| TXT tables | Implemented | [`tests/test_inputs.py`](../tests/test_inputs.py) | Offered |
| CSV files | Implemented | [`tests/test_inputs.py`](../tests/test_inputs.py) | Offered |
| Simple XLSX (cell values only) | Implemented | [`tests/test_inputs.py`](../tests/test_inputs.py) | Offered |
| DOCX paragraphs and simple tables | Implemented | [`tests/test_inputs.py`](../tests/test_inputs.py) | Offered |
| JSON records | Implemented | [`tests/test_inputs.py`](../tests/test_inputs.py) | Offered |
| Financial statements with account codes (TXT) | Implemented | [`skill/references/STATEMENTS.md`](../skill/references/STATEMENTS.md) | Offered |
| PDF, images or narrative text, transcribed by the agent and confirmed by you | Host-dependent | [`skill/references/DATA-FORMATS.md`](../skill/references/DATA-FORMATS.md) | Offered with a warning |
| Complex workbooks: formulas, merged cells, several tables per sheet | Not supported | [`skill/references/DATA-FORMATS.md`](../skill/references/DATA-FORMATS.md) | Not asked |

## Layout and design

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| A4 landscape, 1 to 16 content pages | Implemented | [`tools/request_brief.py`](../tools/request_brief.py) | Offered |
| Letter landscape, 1 to 16 content pages | Implemented | [`tests/test_formats.py`](../tests/test_formats.py) | Offered |
| Portrait (any size) or A3 | Not supported | [`tools/geometry.py`](../tools/geometry.py) | Shown as not supported |
| Optional cover, executive summary, contents and back cover | Implemented | [`docs/GALLERY.md`](GALLERY.md) | Offered |
| Premium, Editorial and Classic chart styles | Implemented | [`docs/GALLERY.md`](GALLERY.md) | Offered |
| 15 chart types | Implemented | [`skill/references/PLAN.md`](../skill/references/PLAN.md) | Not asked |

## Analysis

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| Changes, ranks, gaps, shares, ratios and declared compositions | Implemented | [`tests/test_claims.py`](../tests/test_claims.py) | Offered |
| Series: growth, streaks, peaks, unusual changes, seasonality, projection, scenarios | Implemented | [`tests/test_series.py`](../tests/test_series.py) | Offered with a warning |
| p-values and intervals only with your declaration of independence | Implemented | [`tests/test_stats_core.py`](../tests/test_stats_core.py) | Offered |
| Multiple regression, time-series models, ANOVA, causal analysis | Not supported | [`skill/references/STATISTICS.md`](../skill/references/STATISTICS.md) | Not asked |

## Integrity and review

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| Lexical checks of claims against the data (direction, ranking, comparisons, causes, hand-typed figures) | Implemented | [`tests/test_assertions.py`](../tests/test_assertions.py) | Not asked |
| Verifying that sources or free prose are true | Not supported | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | Not asked |
| Three-level human approval bound to content | Implemented | [`tests/test_approval.py`](../tests/test_approval.py) | Offered |
| Signing or authenticating decisions | Not supported | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | Not asked |

## Imagery

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| Selection from your own image catalogue | Implemented | [`tests/test_photo_intelligence.py`](../tests/test_photo_intelligence.py) | Offered |
| Finding or generating images (only if your agent can and you confirm rights) | Host-dependent | [`skill/references/PHOTOS-IDENTITY.md`](../skill/references/PHOTOS-IDENTITY.md) | Offered with a warning |

## Corporate identity

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| Name, three colours, PNG or restricted SVG logo on cover and back cover | Implemented | [`tests/test_identity.py`](../tests/test_identity.py) | Offered |
| Logo on every page | Not supported | [`tools/premium.py`](../tools/premium.py) | Offered with a warning |

## Output and platforms

| Capability | Real state | Evidence | Prompt Builder |
|---|---|---|---|
| PDF output and fit measurement (needs Microsoft Edge) | Host-dependent | [`skill/references/COMPATIBILITY.md`](../skill/references/COMPATIBILITY.md) | Offered |
| Automatic activation by Claude Code or other hosts | Unverified | [`skill/references/COMPATIBILITY.md`](../skill/references/COMPATIBILITY.md) | Not asked |
| macOS and Linux | Unverified | [`skill/references/COMPATIBILITY.md`](../skill/references/COMPATIBILITY.md) | Not asked |
| Accessibility of the HTML and PDF reports | Unverified | [`skill/references/LIMITATIONS.md`](../skill/references/LIMITATIONS.md) | Not asked |
