# Corporate Editorial Reports

Developed by **Wincenth Matthews Muñoz**. MIT license.

A skill that turns your own data (TXT, CSV, XLSX, JSON, DOCX; PDF through a transcription you confirm) and a
plain-language request into a corporate editorial report: cover, executive summary, one question per page, charts and
tables, in landscape A4 or US Letter. Reports are written in **Spanish**. The figures are recalculated and traceable;
the report stays a draft until a person reviews and approves it.

*En español:* convierte sus datos y un pedido en lenguaje natural en un informe editorial horizontal, con cifras
recalculadas. Queda en borrador hasta que una persona lo revise y apruebe.

## Install

In Claude Code:

    /plugin install corporate-editorial-reports --marketplace Riuryk90/corporate-editorial-reports

In claude.ai: **Plugins > Add > Add marketplace**, with https://github.com/Riuryk90/corporate-editorial-reports.

## What it runs, reads and writes

- Local Python scripts from this folder (standard library only; Pillow is used if present, to resize photos).
- A Chromium-based browser already installed on the machine (Microsoft Edge, or the one named in `REPORT_EDGE`), run
  headless with a temporary profile, to print the PDF and measure the pages. The scripts install nothing; in a disposable
  sandbox without the Noto fonts, Claude may add them to avoid clipped labels.
- It reads the files you give it and writes to the output folder you choose and to the system temporary directory.
- The scripts make no network requests and send no data anywhere. Claude itself reads what you attach, as in any
  conversation.

## Requirements and tested environments

Python 3.12 or later. Without a browser you get HTML only, and a report with charts cannot be approved.

- Windows 11 with Microsoft Edge: tested.
- claude.ai code execution (Linux, Chromium): one run by the author, a report without photographs.
- macOS, other hosts and automatic activation: not tested.

The claim checks are lexical: they verify arithmetic and declared comparisons, not whether your source data or the
interpretation is true. Limits, in Spanish: `skills/corporate-editorial-reports/references/LIMITATIONS.md`.

Documentation: https://riuryk90.github.io/corporate-editorial-reports/ · Source: https://github.com/Riuryk90/corporate-editorial-reports
