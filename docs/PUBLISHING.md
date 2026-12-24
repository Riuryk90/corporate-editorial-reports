# Publishing the Skill, the Prompt Builder and the project page

**English** · [Español](PUBLISHING.es.md) · [Back to the README](../README.md)

**Nothing has been published and GitHub Pages is not enabled.** These are instructions for a later step that only the owner may decide.

## Four ways to distribute the Skill

Situation on 2026-12-24. Each route has its own rules; passing one says nothing about the others, and Skills do not sync between them.

| Route | What you do | What is and is not tested |
|---|---|---|
| **1. Private install** | Build and check the ZIP, compare its SHA-256 with a value sent separately, unzip it and run `python -I -B -X utf8 install.py <empty folder>`. Claude Code loads Skills from `~/.claude/skills/<name>/` or `.claude/skills/<name>/` | Installation tested on Windows 11. Automatic activation by the agent: not tested |
| **2. Custom upload to claude.ai** | Turn on code execution and upload the ZIP under Customize > Skills > Add > Upload skill | The ZIP structure fits the published requirements; running it there is **not tested**. Microsoft Edge is not listed in that environment, so expect no PDF and no fit or visibility checks, and a report with charts cannot be approved there (inference, not tested). The API environment documents Python 3.11 and the engine requires 3.12 |
| **3. Public GitHub repository** | Review the history and every tracked file, commit, push and change the visibility; publish the ZIP hash with the release | Nothing has been pushed or made public. Once public under MIT, copies stay licensed |
| **4. Official directory** | Skills are submitted inside a plugin, from a paid plan, with a GitHub repository; you answer the data questions, accept the directory terms and wait for review | Not started: the plugin layer and its icon do not exist. No date can be promised for a listing |

Never hand over a copy of your working folder with its `.git` directory: share the built ZIP.

## Before publishing anything

1. **Licence.** MIT (`LICENSE`). Check beforehand that nothing you cannot redistribute is included.
2. **Visibility.** Assume the site will be **public on the internet, even when the repository is private**, until you have checked the plan, the account that owns the repository and the Pages settings. Visibility depends on the plan: GitHub Free publishes only from public repositories; paid plans also publish from private repositories, and the site is still public unless configured otherwise. Only organisations on GitHub Enterprise Cloud can publish a project site privately, with access control. Check the current terms in GitHub's documentation: [creating a site](https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site) and [changing its visibility](https://docs.github.com/en/enterprise-cloud@latest/pages/getting-started-with-github-pages/changing-the-visibility-of-your-github-pages-site).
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

> Corporate Editorial Reports is an Agent Skill that builds multi-page HTML and PDF reports from TXT, CSV, XLSX, DOCX and JSON data. A deterministic engine computes every figure and checks what can be checked; your AI agent writes the narrative; you review and approve. It ships three chart styles, corporate identity, image selection from your own library and a browser-only Prompt Builder. Reports are written in Spanish. MIT licensed. Experimental: not independently validated.

**Suggested topics:** `agent-skills`, `reporting`, `report-generator`, `data-visualization`, `editorial-design`, `html-report`, `pdf-generation`, `financial-reporting`, `spanish`, `python`.

**Social preview:** upload [brand/social-preview.png](brand/social-preview.png) (1280×640) in **Settings → General → Social preview**.

Skill directories and marketplaces each have their own rules for names, icons and search. None has been checked, and listing in them is not claimed. A topic naming a host would suggest a compatibility that is not verified: add one only after testing it.
