# Prompt library

**English** · [Español](PROMPT-LIBRARY.es.md) · [Back to the README](../README.md)

48 prompts to copy into your agent. Replace file names and figures with yours. **Reports come out in Spanish**, the only report language the engine supports, even when you write in English. No prompt can approve a report.

## Index

- **Beginners**: [B1](#b1) · [B2](#b2) · [B3](#b3) · [B4](#b4)
- **Editorial design**: [D1](#d1) · [D2](#d2) · [D3](#d3) · [D4](#d4)
- **Corporate identity**: [I1](#i1) · [I2](#i2) · [I3](#i3)
- **Financial analysis**: [F1](#f1) · [F2](#f2) · [F3](#f3) · [F4](#f4)
- **Period comparisons**: [P1](#p1) · [P2](#p2) · [P3](#p3)
- **Time series**: [T1](#t1) · [T2](#t2) · [T3](#t3) · [T4](#t4)
- **Statistical analysis**: [S1](#s1) · [S2](#s2) · [S3](#s3) · [S4](#s4)
- **Data quality**: [Q1](#q1) · [Q2](#q2) · [Q3](#q3) · [Q4](#q4)
- **Executive narrative**: [N1](#n1) · [N2](#n2) · [N3](#n3)
- **Photo intelligence**: [H1](#h1) · [H2](#h2) · [H3](#h3)
- **Human review**: [R1](#r1) · [R2](#r2) · [R3](#r3)
- **Advanced configuration**: [A1](#a1) · [A2](#a2) · [A3](#a3)
- **Industry cases**: [X1](#x1) · [X2](#x2) · [X3](#x3) · [X4](#x4) · [X5](#x5) · [X6](#x6)

## Beginners

<a id="b1"></a>

### B1 · First report from one table

**Objective:** Get a complete draft without knowing anything about the tool.  
**Data needed:** One file with two periods, a unit per figure.

**Prompt**

```text
Using the corporate-editorial-reports skill and the file data.csv, prepare a report in Spanish for management, six content pages, with cover and contents, A4 landscape. Ask me only what you cannot decide yourself.
```

**Expected result:** HTML, PDF and review sheet, as a draft pending your review.  
**Options:** Number of pages, no contents, no back cover.  
**Limits:** If the data only supports fewer pages, you get fewer.

<a id="b2"></a>

### B2 · I do not know what to ask

**Objective:** Discover which questions the data can answer before committing.  
**Data needed:** Any supported data file.

**Prompt**

```text
Inspect data.csv and tell me, without building anything yet, which questions these figures can answer, which they cannot, and what information is missing.
```

**Expected result:** A list of candidate questions with their limits.  
**Options:** Name the decision you are preparing.  
**Limits:** Candidates are not conclusions.

<a id="b3"></a>

### B3 · Simple year-on-year

**Objective:** Show what improved and what worsened.  
**Data needed:** Two years per indicator; which direction is better, when it applies.

**Prompt**

```text
Compare 2026 with 2025 using data.csv. Report in Spanish, five content pages. Say clearly what improved, what worsened and what cannot be judged because no better direction was declared.
```

**Expected result:** Changes computed by the engine, judged only where you declared a rule.  
**Options:** Add the column Mejor (mayor/menor).  
**Limits:** Two observations are a change, not a trend.

<a id="b4"></a>

### B4 · Explain the report to me

**Objective:** Understand what was calculated and what is opinion.  
**Data needed:** A report already built.

**Prompt**

```text
Walk me through the report in the folder salida page by page: which sentences are calculated, which are your interpretation, and which warnings remain.
```

**Expected result:** A plain explanation using evidence-map.md.  
**Options:** Ask for one page only.  
**Limits:** The explanation does not approve anything.

## Editorial design

<a id="d1"></a>

### D1 · Board-ready premium report

**Objective:** A dense but readable report for a board.  
**Data needed:** Data with comparators or several periods.

**Prompt**

```text
Prepare a report in Spanish for the board using data.xlsx: premium charts, ten content pages, cover, executive summary on its own page, contents and back cover. Lead each page with a conclusion, not a topic.
```

**Expected result:** Conclusion headlines, key figures on the summary, decisions page at the end.  
**Options:** Cover style: full, split or type.  
**Limits:** Only simple XLSX cell values are read.

<a id="d2"></a>

### D2 · Sober institutional report

**Objective:** A restrained look for regulators, auditors or committees.  
**Data needed:** Any supported data.

**Prompt**

```text
Build the report from data.txt with gráficos sobrios, no images, typographic cover, method page included. Keep wording formal and short.
```

**Expected result:** Editorial chart style and a type cover.  
**Options:** Light back cover.  
**Limits:** Style does not change figures.

<a id="d3"></a>

### D3 · Keep the classic look

**Objective:** Continue a series of reports made with the classic charts.  
**Data needed:** This period's data and, ideally, the previous plan.

**Prompt**

```text
Update last quarter's report with data.csv using gráficos clásicos and the same page order as plan-anterior.json. Tell me which conclusions no longer hold.
```

**Expected result:** A new draft plus a list of claims that changed or were refuted.  
**Options:** Compare both versions with quality_diff.  
**Limits:** Previous approvals do not carry over to changed content.

<a id="d4"></a>

### D4 · Three-page executive brief

**Objective:** The essentials on very few pages.  
**Data needed:** A table with the indicators that matter.

**Prompt**

```text
Make a three-content-page report from data.csv for the general manager: the three things to know. No contents page, no back cover, no images. List what you left out.
```

**Expected result:** A short report and the list of questions that did not fit.  
**Options:** One to sixteen content pages.  
**Limits:** Fewer pages means real omissions.

## Corporate identity

<a id="i1"></a>

### I1 · Apply logo and colours

**Objective:** Make the report look like your organisation.  
**Data needed:** PNG or restricted SVG logo; three HEX colours.

**Prompt**

```text
Use logo.svg and these colours: primary #0d3352, secondary #3f6b8a, accent #b4752b. Organisation: Example Organisation. Keep favourable and unfavourable colours as they are.
```

**Expected result:** Logo on cover and back cover, colours applied.  
**Options:** Add fonts from the catalogue.  
**Limits:** No logo on inner pages; accessibility not certified.

<a id="i2"></a>

### I2 · Follow a brand manual

**Objective:** Translate a manual into what the report can apply.  
**Data needed:** The manual pages you may share; logo file.

**Prompt**

```text
Read the brand notes I pasted below, create the identity profile with what the skill supports, and list every rule of the manual that you could not apply.
```

**Expected result:** A profile plus an explicit gap list.  
**Options:** Ask for contrast warnings.  
**Limits:** Grids, proprietary fonts and clear-space rules are not enforced.

<a id="i3"></a>

### I3 · No logo available

**Objective:** A clean identity with just the name.  
**Data needed:** The exact legal or trade name.

**Prompt**

```text
Build the report with the organisation name as a typographic mark, no logo. Primary colour #23403a. Do not invent a logo or symbol.
```

**Expected result:** Wordmark on cover and back cover.  
**Options:** Choose a catalogue font for headings.  
**Limits:** Fonts apply only if installed.

## Financial analysis

<a id="f1"></a>

### F1 · Balance sheet between two dates

**Objective:** Explain how assets, liabilities and equity changed.  
**Data needed:** Statement TXT per date with account codes and declared relationships.

**Prompt**

```text
Analyse estado-2025.txt and estado-2026.txt. Show what moved the total, how the mix shifted and what deserves attention. Suggest account hierarchies but ask me before using them.
```

**Expected result:** Bridge and composition pages, tables with account codes.  
**Options:** State the unit if the files do not.  
**Limits:** No ROE, ROA or efficiency ratios are computed.

<a id="f2"></a>

### F2 · Competitive benchmark

**Objective:** Position your entity against peers.  
**Data needed:** Same indicators for 2 to 10 entities, two periods.

**Prompt**

```text
Using banks.xlsx, show where Example Bank gained and lost ground against its peers between 2025 and 2026, for the steering committee, eight content pages. Do not call any peer the leader unless the data declares which direction is better.
```

**Expected result:** Position table, rankings, gaps and priorities.  
**Options:** Name the focus entity.  
**Limits:** It does not check that the peers' figures are comparable beyond what the files declare.

<a id="f3"></a>

### F3 · Income, costs and efficiency

**Objective:** See whether costs grow faster than activity.  
**Data needed:** Income, costs and a volume measure.

**Prompt**

```text
From data.csv, compare how income, operating expense and volume changed, and compute cost per unit of volume. Tell me which definitions you assumed and ask if the two figures share the same scope.
```

**Expected result:** Comparisons of change plus an arithmetic ratio with its caveats.  
**Options:** Ask for a chart per indicator.  
**Limits:** The ratio has no regulatory definition.

<a id="f4"></a>

### F4 · What explains a total

**Objective:** Break a total change into its declared parts.  
**Data needed:** A total, its parts and your confirmation of the relationship.

**Prompt**

```text
Operating income equals net interest plus fees plus other income; I confirm it. Show how much each part contributed to the change and whether the mix shifted.
```

**Expected result:** Bridge and 100 % composition.  
**Options:** Subtractions are allowed when declared.  
**Limits:** If the parts do not add up, it is not decomposed.

## Period comparisons

<a id="p1"></a>

### P1 · Change with a better rule

**Objective:** Separate favourable from unfavourable changes.  
**Data needed:** Two periods and the Mejor column.

**Prompt**

```text
Compare both periods in data.csv and group the pages into what improved, what worsened and what is neutral.
```

**Expected result:** Change charts with favourable and unfavourable marks.  
**Options:** Limit to selected indicators.  
**Limits:** Without a declared rule there is no judgement.

<a id="p2"></a>

### P2 · Two specific periods inside a series

**Objective:** Compare two chosen months keeping the history visible.  
**Data needed:** A monthly series of three periods or more.

**Prompt**

```text
My data.csv is monthly. Compare May 2026 with April 2026 as the main comparison, and add one page showing the whole series with both months highlighted.
```

**Expected result:** A main comparison plus a highlighted series chart.  
**Options:** Choose any two periods present.  
**Limits:** Series charts need at least 120 mm and no side image.

<a id="p3"></a>

### P3 · Same quarter, previous year

**Objective:** Avoid comparing across seasons.  
**Data needed:** Quarterly data for at least two years.

**Prompt**

```text
Report the latest quarter against the same quarter of the previous year, and mention the quarter just before only as context.
```

**Expected result:** Year-on-year main comparison.  
**Options:** Ask for cumulative and annual growth.  
**Limits:** Missing quarters are reported, never filled.

## Time series

<a id="t1"></a>

### T1 · How did we evolve?

**Objective:** A narrative over many periods.  
**Data needed:** At least five periods; twelve or more work better.

**Prompt**

```text
Using data.txt, show how the business evolved over the whole series: levels, streaks, peaks and the current position. Six content pages.
```

**Expected result:** Small multiples overview and series pages.  
**Options:** Show a proportion instead of a count.  
**Limits:** A slope is a description, not a proof of trend.

<a id="t2"></a>

### T2 · Is anything out of the ordinary?

**Objective:** Find unusual steps worth investigating.  
**Data needed:** Nine or more periods.

**Prompt**

```text
Check the series in data.txt for unusual changes. For each one, show it on the chart and tell me what to verify; do not propose a cause as fact.
```

**Expected result:** Flagged steps with a research question.  
**Options:** Add your knowledge of events as hypotheses.  
**Limits:** A flag can be a false alarm.

<a id="t3"></a>

### T3 · Seasonality

**Objective:** Know whether a pattern repeats every year.  
**Data needed:** Three complete years of months or quarters.

**Prompt**

```text
Does any indicator in data.csv reach its maximum or minimum at the same time every year? Show it only where the engine verifies it.
```

**Expected result:** Seasonality statements where supported, an abstention otherwise.  
**Options:** Combine with year-on-year comparison.  
**Limits:** Past repetition does not guarantee the future.

<a id="t4"></a>

### T4 · Reference projection and scenarios

**Objective:** Plan with conditional paths.  
**Data needed:** Eight periods or more.

**Prompt**

```text
Give me a reference projection for loans and three scenarios based on variations already observed. Make clear they are conditional and have no probability.
```

**Expected result:** Dashed projected values with the backtest error.  
**Options:** Change the horizon.  
**Limits:** No prediction intervals; not a forecast to promise.

## Statistical analysis

<a id="s1"></a>

### S1 · Trend with a declared assumption

**Objective:** Add a test only if you can defend independence.  
**Data needed:** Five or more periods.

**Prompt**

```text
Describe the trend of complaints. If a significance test is possible, show me the declaration in the review sheet and let me fill it in; never fill it yourself.
```

**Expected result:** Slope; a p-value only after your declaration and without detected dependence.  
**Options:** Stay descriptive.  
**Limits:** Declaring independence does not make it true.

<a id="s2"></a>

### S2 · Do two indicators move together?

**Objective:** Explore an association without claiming cause.  
**Data needed:** Eight or more paired periods.

**Prompt**

```text
Explore whether digital transactions and delinquency move together, in levels and in changes. Tell me if the result depends on a single step.
```

**Expected result:** Coefficients with their caveats, no p-value.  
**Options:** Compare as proportions of a total.  
**Limits:** A third variable may explain it; correlation is not cause.

<a id="s3"></a>

### S3 · Compare two proportions

**Objective:** Difference in percentage points between groups or periods.  
**Data needed:** Success and total counts in the same unit.

**Prompt**

```text
Compare the share of tickets solved on time in 2025 and 2026. These are all tickets, not a sample, so report the difference without intervals.
```

**Expected result:** Both proportions and the difference in pp.  
**Options:** If it is a sample of independent cases, say so and declare it.  
**Limits:** A full count has no sampling error.

<a id="s4"></a>

### S4 · Volume or price?

**Objective:** Split a change into volume and price effects.  
**Data needed:** Total, volume and unit price that reconcile.

**Prompt**

```text
Decompose the change of fee income into number of transactions and average fee. Show whatever remains unexplained.
```

**Expected result:** Both effects and any residual.  
**Options:** Chart volume and price side by side.  
**Limits:** The identity must reconcile; it is arithmetic, not causation.

## Data quality

<a id="q1"></a>

### Q1 · Audit the file first

**Objective:** Catch duplicates, mixed units and incomplete universes.  
**Data needed:** The raw file.

**Prompt**

```text
Before any report, inspect data.csv and list duplicates, conflicting values, missing units, gaps and incompatible bases. Do not fix anything silently.
```

**Expected result:** A problem list with the affected lines.  
**Options:** Ask for a corrected copy after you decide.  
**Limits:** The engine cannot know whether a figure is true.

<a id="q2"></a>

### Q2 · From a PDF, with your confirmation

**Objective:** Use figures from a document safely.  
**Data needed:** The PDF or scan.

**Prompt**

```text
Transcribe the tables of report.pdf to anchored text with file and line for every figure, show me the transcription and wait for my confirmation before building anything.
```

**Expected result:** A table for you to check, then the report.  
**Options:** Ask how many figures were left out.  
**Limits:** Anchoring proves the figure is on the line, not that it was assigned correctly.

<a id="q3"></a>

### Q3 · Prepare a complex spreadsheet

**Objective:** Turn a messy workbook into readable input and keep a record.  
**Data needed:** The workbook; which sheet and range matter.

**Prompt**

```text
My workbook has several tables and formulas. Extract only the range I indicate into a simple table, write transformacion.md with source hash, rules and control totals, and tell me that the skill did not verify this step.
```

**Expected result:** A clean table and a traceable transformation record.  
**Options:** Ask for reconciliation against totals.  
**Limits:** That transformation is the agent's work, not a verified one.

<a id="q4"></a>

### Q4 · Gaps and missing units

**Objective:** Decide what to do with incomplete data.  
**Data needed:** A series with gaps.

**Prompt**

```text
Build with the data as it is: report the missing periods, do not interpolate, and exclude any figure whose unit is unknown, telling me which.
```

**Expected result:** A report that shows its holes.  
**Options:** Provide the unit and rebuild.  
**Limits:** Lines break at missing periods.

## Executive narrative

<a id="n1"></a>

### N1 · Thesis and decisions

**Objective:** A report that argues and ends in actions.  
**Data needed:** Data and the decision to be made.

**Prompt**

```text
The committee must decide next year's priorities. Open with a one-sentence thesis, order pages as an argument and close with at most four recommendations, each tied to the figures it rests on.
```

**Expected result:** Summary thesis and a decisions page with premises.  
**Options:** Ask for items to investigate.  
**Limits:** Recommendations are interpretation and need your review.

<a id="n2"></a>

### N2 · For a non-specialist audience

**Objective:** Same figures, plainer language.  
**Data needed:** Any data.

**Prompt**

```text
The readers are community members without financial training. Avoid acronyms, explain each indicator in a short sentence and keep every reservation and negation.
```

**Expected result:** A plainer report with the same certainty.  
**Options:** Check rewrites with style.py.  
**Limits:** Readability is not measured automatically.

<a id="n3"></a>

### N3 · Say what cannot be concluded

**Objective:** Make limits explicit to avoid overreading.  
**Data needed:** Data and your open questions.

**Prompt**

```text
For each of my questions, state whether it was answered, partly answered or cannot be answered with these files, and what file would be needed.
```

**Expected result:** A coverage table in the review sheet and limits on the pages.  
**Options:** Add the questions to the request.  
**Limits:** Coverage is the writer's judgement.

## Photo intelligence

<a id="h1"></a>

### H1 · Use my image library

**Objective:** Add imagery that supports, without crowding charts.  
**Data needed:** A folder of images you may use; who is in them.

**Prompt**

```text
Catalogue the folder fotos, look at each image, tag any with minors, and use them with fotografía en la mayoría de las páginas only where relevant. Tell me what was discarded and why.
```

**Expected result:** Selected images with reasons and the embedded resolution.  
**Options:** Set the output for print (300 ppi).  
**Limits:** Rights are your declaration; relevance needs your eyes.

<a id="h2"></a>

### H2 · Cover and back cover only

**Objective:** Keep interior pages clean.  
**Data needed:** Two or three images.

**Prompt**

```text
Use fotografía institucional: cover, contents and back cover only. Keep inner pages for charts.
```

**Expected result:** Images on the front and back matter.  
**Options:** Choose a split cover.  
**Limits:** An image under 150 ppi is rejected.

<a id="h3"></a>

### H3 · Audit a catalogue

**Objective:** Know which images are usable before building.  
**Data needed:** The image folder.

**Prompt**

```text
Without building a report, review the images in fotos: resolution, possible people or minors, clichés, unknown rights. Propose which to keep; do not publish or upload them anywhere.
```

**Expected result:** A short table per image.  
**Options:** Add concepts to each image.  
**Limits:** Your AI provider receives the images the agent opens.

## Human review

<a id="r1"></a>

### R1 · Guide my review

**Objective:** Review efficiently without skipping the risky parts.  
**Data needed:** A built report.

**Prompt**

```text
Open the review sheet with me: tell me which texts have warnings or objections, what is interpretation and what each page must show. Do not decide for me.
```

**Expected result:** A prioritised review path.  
**Options:** Start with pages with charts.  
**Limits:** Only you can approve.

<a id="r2"></a>

### R2 · Apply my decisions

**Objective:** Rebuild keeping what you already accepted.  
**Data needed:** decisiones.json exported by you.

**Prompt**

```text
Apply decisiones.json: read every comment, including those on accepted texts, fix the plan, rebuild with the approvals and tell me what became pending again and why.
```

**Expected result:** A new version with only changed items pending.  
**Options:** Add review notes for each change.  
**Limits:** The agent must not edit the decisions file.

<a id="r3"></a>

### R3 · What changed between versions?

**Objective:** Make sure nothing was lost when fixing something.  
**Data needed:** Two output folders.

**Prompt**

```text
Copy the current output before changing it, rebuild, then compare both versions and report any lost figure, source, warning or smaller type.
```

**Expected result:** A difference report with regressions flagged.  
**Options:** Declare expected changes.  
**Limits:** It does not say which version is better.

## Advanced configuration

<a id="a1"></a>

### A1 · My questions, in my order

**Objective:** Control the argument page by page.  
**Data needed:** Exact indicator names as in the data.

**Prompt**

```text
Create a brief with these questions in this order, each with its indicators and preferred chart, and complete the remaining pages with your own. Say if a chart is not valid for that data.
```

**Expected result:** Your questions first, engine questions after.  
**Options:** Fix the image per page.  
**Limits:** Unknown keys or invalid charts are rejected.

<a id="a2"></a>

### A2 · Reproduce and verify

**Objective:** Check that a report matches its inputs.  
**Data needed:** Original inputs, plan and output folder.

**Prompt**

```text
Run verify on the folder salida with the same data, request and plan, and explain the result without rebuilding anything.
```

**Expected result:** PASS or FAIL with the checks behind it.  
**Options:** Check the package hash too.  
**Limits:** Only with the same engine version; a match is not truth.

<a id="a3"></a>

### A3 · Choose the chart for the question

**Objective:** Replace a chart that needs explaining.  
**Data needed:** A built report and the page number.

**Prompt**

```text
Page 4 is hard to read. Try the compositions and charts that answer the same question, keep every figure and source, and show me the options before choosing.
```

**Expected result:** Alternatives measured in the browser.  
**Options:** Use automatic composition.  
**Limits:** The engine scores geometry, not taste.

## Industry cases

<a id="x1"></a>

### X1 · Property administration: common expenses

**Objective:** Explain the monthly expenses to the committee.  
**Data needed:** Expenses by category for at least two months; no resident names.

**Prompt**

```text
From gastos.csv, report to the building committee what changed between April and May, which categories explain most of the change and what should be checked. Do not include any personal data.
```

**Expected result:** Changes, shares and items to verify.  
**Options:** Add the whole series if you have it.  
**Limits:** Declare the total-and-parts relationship to decompose it.

<a id="x2"></a>

### X2 · Retail sales by store

**Objective:** Compare stores and periods.  
**Data needed:** Sales, tickets and units for up to ten stores.

**Prompt**

```text
Compare my stores in ventas.csv between the two seasons: which grew through more tickets and which through a higher average ticket.
```

**Expected result:** Rankings and a volume-and-price reading.  
**Options:** Group stores if there are more than ten.  
**Limits:** Grouping done by the agent is not verified by the skill.

<a id="x3"></a>

### X3 · Human resources indicators

**Objective:** Report headcount, turnover and training.  
**Data needed:** Aggregated indicators only; never individual records.

**Prompt**

```text
Using only the aggregated file personas.csv, report what changed in headcount, turnover, training and accidents. Do not ask for or include individual data.
```

**Expected result:** A sustainability-style report.  
**Options:** Declare which direction is better.  
**Limits:** Small groups may identify people: check before sharing.

<a id="x4"></a>

### X4 · Project portfolio

**Objective:** Show progress, deviation and budget use.  
**Data needed:** Planned and actual values per project or month.

**Prompt**

```text
From proyectos.csv, show planned against actual progress and spending, flag the projects with the largest gap and say what evidence is missing to explain it.
```

**Expected result:** Gaps and a follow-up list.  
**Options:** Treat plan and actual as two entities or two periods.  
**Limits:** No schedule or Gantt charts.

<a id="x5"></a>

### X5 · Transport operations

**Objective:** Understand cost, punctuality and fleet use.  
**Data needed:** Trips, kilometres, cost, punctuality and fleet for two periods.

**Prompt**

```text
With operacion.json, explain why cost rose, how punctuality moved and whether the new trucks are paying off. Show cost per shipment and per tonne and state their limits.
```

**Expected result:** Ratios with caveats and a decisions page.  
**Options:** Add the monthly series.  
**Limits:** Why cost rose can only be a hypothesis.

<a id="x6"></a>

### X6 · School or institution board

**Objective:** Bring a small board the year's picture.  
**Data needed:** Enrolment, withdrawals, attendance, results; aggregated.

**Prompt**

```text
Prepare a five-page report for the parents' board comparing both years and the neighbouring school: why did withdrawals rise and what should we concentrate on? Treat causes as hypotheses.
```

**Expected result:** Comparisons, a hypothesis list and next data to gather.  
**Options:** Remove the comparator school.  
**Limits:** Schools of different size are not comparable in raw counts.
