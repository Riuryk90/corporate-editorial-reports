# Publishing the Prompt Builder and the project page

**English** · [Español](PUBLISHING.es.md) · [Back to the README](../README.md)

**Nothing has been published and GitHub Pages is not enabled.** These are instructions for a later step that only the owner may decide.

## Before publishing anything

1. **Licence.** There is none yet (decision LIC-01 is open). Publishing without one does not let others reuse the work.
2. **Visibility.** A GitHub Pages site is public on the internet even when the repository is private, and publishing from a private repository needs a paid GitHub plan. Check the current terms in GitHub's documentation.
3. **Content review.** Every versioned file must be publishable: no real data, private images, credentials, user paths or private names.
4. **Images.** Only the gallery images generated from synthetic data and script-drawn illustrations. Never the private photo collection.
5. **Checks.** Run `python -I -B -X utf8 docs/checks/check_docs.py` and fix every FAIL.

## Option A (recommended): publish only the wizard with GitHub Actions

Only `docs/wizard` is uploaded, so the rest of the documentation is not turned into a website. In the repository, set **Settings → Pages → Source → GitHub Actions**, then add `.github/workflows/pages.yml`:

```yaml
name: pages
on:
  workflow_dispatch:
permissions:
  contents: read
  pages: write
  id-token: write
concurrency:
  group: pages
  cancel-in-progress: false
jobs:
  deploy:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v3
        with:
          path: docs/wizard
      - id: deployment
        uses: actions/deploy-pages@v4
```

It runs only when started by hand. This workflow has **not been tested**; check the current major versions of the actions before using it.

## Option B: publish the `docs` folder from a branch

**Settings → Pages → Deploy from a branch → `main` / `docs`.** Simpler, but every file under `docs/` becomes reachable as a web page. The wizard would be at `/wizard/`.

## After publishing

- Open the site and confirm that the steps appear, a prompt is generated and the browser's network panel shows only the site's own files.
- Add the address to the README and to the repository's **About** field.
- To withdraw it, unpublish in **Settings → Pages**. Copies may remain in caches and search engines.

The wizard needs no server: opening `docs/wizard/index.html` from a downloaded copy of the repository is enough.

## Discovery metadata

**Short description** (About field):

> Experimental Agent Skill that turns your data into a Spanish editorial report: figures recalculated, claims checked, nothing approved without you.

**Long description:**

> Corporate Editorial Reports is an Agent Skill that builds multi-page HTML and PDF reports from TXT, CSV, XLSX, DOCX and JSON data. A deterministic engine computes every figure and checks what can be checked; your AI agent writes the narrative; you review and approve. It ships three chart styles, corporate identity, image selection from your own library and a browser-only Prompt Builder. Reports are written in Spanish. Experimental: not independently validated and not yet licensed.

**Suggested topics:** `agent-skills`, `reporting`, `report-generator`, `data-visualization`, `editorial-design`, `html-report`, `pdf-generation`, `financial-reporting`, `spanish`, `python`.

**Social preview:** upload [brand/social-preview.png](brand/social-preview.png) (1280×640) in **Settings → General → Social preview**.

Skill directories and marketplaces each have their own rules for names, icons and search. None has been checked, and listing in them is not claimed. A topic naming a host would suggest a compatibility that is not verified: add one only after testing it.
