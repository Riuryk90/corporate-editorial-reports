/* Prompt Builder. Plain JavaScript, no dependencies, no network, no storage. User text is only ever written with
   textContent or value, never as HTML. */
(function () {
  "use strict";

  const CAP = window.CER_CAPABILITIES;
  const TEMPLATES = window.CER_TEMPLATES;
  const LOCALES = window.CER_LOCALES;

  const STEPS = ["context", "style", "structure", "analytics", "imagery", "deliverables", "samples", "colors", "logo", "comments"];
  const QUICK = ["context", "style", "deliverables", "comments"];
  const OPTIONS = {
    industry: ["management", "finance", "property", "technology", "logistics", "retail", "hr", "education", "projects", "sustainability", "other"],
    audience: ["board", "technical", "clients", "public", "committee", "investors", "other"],
    inputs: ["txt", "csv", "xlsx", "docx", "json", "statements", "pdf", "images", "text"],
    periods: ["unknown", "2", "3-4", "5-7", "8", "9-35", "36+"],
    entities: ["unknown", "one", "several", "many"],
    style: ["premium", "editorial", "classic"],
    pageSize: ["a4", "letter"],   // landscape only: the combinations the engine has tested
    pages: ["auto", "4", "6", "8", "10", "12", "16", "other"],
    cover: ["auto", "full", "split", "type"],
    structure: ["cover", "summary", "contents", "analysis", "recommendations", "back"],
    analytics: ["quality", "comparison", "findings", "series", "anomalies", "seasonality", "projection", "correlation", "decomposition", "proportions", "distribution"],
    photography: ["none", "library", "agent"],
    photoPreference: ["institucional", "premium", "visual"],
    deliverables: ["pdf", "html", "review", "evidence", "quality"],
    logoPlacement: ["auto", "cover", "coverBack", "all"],
    purpose: ["inspiration", "candidate", "both"]
  };
  const PALETTES = {
    navy: ["#0d3352", "#3f6b8a", "#b4752b"], forest: ["#23403a", "#5d7f73", "#b3672f"],
    indigo: ["#1d2b53", "#51689c", "#0f7c78"], slate: ["#14323f", "#4d7a78", "#a8622d"]
  };
  const TEXT_LIMITS = { industryOther: 80, audienceOther: 80, organisation: 120, entity: 120, pagesOther: 120, title: 70, comments: 4000, sampleNotes: 1000, manual: 2000 };
  const HEX = /^#[0-9a-fA-F]{6}$/;
  // First bytes of each raster type; a file is listed only if they match its declared type and the browser decodes it.
  const SIGNATURES = { "image/png": /^\x89PNG\r\n\x1a\n/, "image/jpeg": /^\xff\xd8\xff/, "image/webp": /^RIFF[\s\S]{4}WEBP/ };
  const MAX_FILE = 20 * 1024 * 1024;

  function fresh() {
    return {
      industry: "", industryOther: "", audience: "", audienceOther: "", organisation: "", entity: "", inputs: [], periods: "unknown", entities: "unknown",
      style: "premium", pageSize: "a4", pages: "auto", pagesOther: "", cover: "auto",
      structure: ["cover", "summary", "contents", "analysis", "recommendations", "back"], analytics: ["quality", "comparison", "findings"],
      photography: "none", photoPreference: "premium", deliverables: ["pdf", "html", "review"], sampleNotes: "",
      useColors: false, primary: "#0d3352", secondary: "#3f6b8a", accent: "#b4752b", manual: "",
      logoPlacement: "auto", title: "", comments: ""
    };
  }

  const noFiles = () => ({ samples: [], logo: null, logoRejected: "", skipped: false });
  let config = fresh();
  let files = noFiles();
  let pending = Promise.resolve();   // one queue for sample images: the check is asynchronous, the attach order is kept
  let logoTurn = 0;
  let suggested = [];
  const ui = { template: "", lang: (navigator.language || "en").toLowerCase().startsWith("es") ? "es" : "en", mode: "advanced", step: "context", theme: "auto" };

  const $ = (selector) => document.querySelector(selector);

  function t(key, vars) {
    let value = key.split(".").reduce((node, part) => (node == null ? node : node[part]), LOCALES[ui.lang]);
    if (value == null) return key;
    if (vars && typeof value === "string") value = value.replace(/\{(\w+)\}/g, (m, name) => (name in vars ? vars[name] : m));
    return value;
  }

  function h(tag, props, ...children) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(props || {})) {
      if (value === false || value == null) continue;
      if (key === "class") el.className = value;
      else if (key === "text") el.textContent = value;
      else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
      else if (key in el && key !== "list" && key !== "form") el[key] = value;
      else el.setAttribute(key, value === true ? "" : value);
    }
    el.append(...children.flat().filter((child) => child != null && child !== false));
    return el;
  }

  const visibleSteps = () => (ui.mode === "quick" ? QUICK : STEPS);
  const has = (list, value) => list.includes(value);

  /* ---------- controls ---------- */

  function change(key, value, rerender = true) {
    config[key] = value;
    if (rerender) render(); else update();
  }

  function choice(type, name, value, checked, label, help, extra = {}) {
    const input = h("input", { type, name, value, id: `${name}-${value}`, checked, disabled: !!extra.disabled, onchange: extra.onchange });
    return h("label", { class: "option" }, extra.image ? h("img", { src: extra.image, alt: "", width: 480, height: 339 }) : null,
      input, h("span", {}, h("b", { text: label }), help ? h("small", { text: help }) : null));
  }

  function radios(key, values, group, opts = {}) {
    return h("fieldset", {}, h("legend", { text: opts.legend || t(`${group}.label`) }),
      h("div", { class: opts.visual ? "options visual" : "options" }, values.map((value) =>
        choice("radio", key, value, config[key] === value, opts.label ? opts.label(value) : t(`${group}.${value}`),
          opts.help ? opts.help(value) : "", { onchange: () => change(key, value), image: opts.image && opts.image(value) }))),
      opts.note ? h("p", { class: "help", text: opts.note }) : null);
  }

  function checks(key, values, group, opts = {}) {
    return h("fieldset", {}, h("legend", { text: t(`${group}.label`) }),
      h("div", { class: "options" }, values.map((value) => {
        const locked = opts.locked === value;
        return choice("checkbox", key, value, has(config[key], value), t(`${group}.${value}`), opts.help ? opts.help(value) : "", {
          disabled: locked,
          onchange: (event) => {
            const next = new Set(config[key]);
            if (event.target.checked) next.add(value); else next.delete(value);
            change(key, values.filter((v) => next.has(v)));
          }
        });
      })));
  }

  function textField(key, label, opts = {}) {
    const input = h(opts.area ? "textarea" : "input", {
      id: key, value: config[key], maxLength: TEXT_LIMITS[key], rows: opts.area ? opts.rows || 4 : null,
      type: opts.area ? null : "text", required: !!opts.required, "aria-invalid": opts.required && !config[key].trim() ? "true" : null,
      oninput: (event) => {
        config[key] = event.target.value;
        if (opts.required) event.target.setAttribute("aria-invalid", String(!event.target.value.trim()));
        update();
      }
    });
    return h("label", { class: "field", for: key }, h("span", { text: opts.required ? `${label} (${t("required").toLowerCase()})` : label }), input, opts.help ? h("small", { class: "help", text: opts.help }) : null);
  }

  function select(key, values, group) {
    return h("label", { class: "field", for: key }, h("span", { text: t(`${group}.label`) }),
      h("select", { id: key, onchange: (event) => change(key, event.target.value) },
        (values[0] === "unknown" ? [] : [h("option", { value: "", text: t(`${group}.choose`), selected: !config[key] })]),
        values.map((value) => h("option", { value, text: t(`${group}.${value}`), selected: config[key] === value }))));
  }

  /* ---------- steps ---------- */

  const RENDER = {
    context() {
      return [
        h("div", { class: "field" }, h("label", { for: "template" }, h("span", { text: t("template") })),
          h("div", { class: "actions" },
            h("select", { id: "template", onchange: (event) => { ui.template = event.target.value; } },
              h("option", { value: "", text: t("templateNone") }), TEMPLATES.map((tpl) => h("option", { value: tpl.id, text: t(`industry.${tpl.industry}`), selected: ui.template === tpl.id }))),
            h("button", { type: "button", id: "apply-template", text: t("templateApply"), onclick: () => applyTemplate(ui.template) }))),
        select("industry", OPTIONS.industry, "industry"),
        config.industry === "other" ? textField("industryOther", t("specify"), { required: true }) : null,
        select("audience", OPTIONS.audience, "audience"),
        config.audience === "other" ? textField("audienceOther", t("specify"), { required: true }) : null,
        textField("organisation", `${t("organisation")} (${t("optional")})`, { help: t("organisationHelp") }),
        textField("entity", t("entity"), { help: t("entityHelp") }),
        checks("inputs", OPTIONS.inputs, "inputs"),
        select("periods", OPTIONS.periods, "periods"),
        select("entities", OPTIONS.entities, "entities"),
        h("fieldset", {}, h("legend", { text: t("reportLanguage.label") }), h("div", { class: "options" },
          choice("radio", "reportLanguage", "es", true, t("reportLanguage.es"), t("reportLanguage.esHelp")),
          choice("radio", "reportLanguage", "other", false, t("reportLanguage.other"), t("reportLanguage.otherHelp"), { disabled: true })))
      ];
    },
    style() {
      return [
        radios("style", OPTIONS.style, "style", { visual: true, help: (v) => t(`style.${v}Help`), image: (v) => `assets/style-${v}.png` }),
        h("fieldset", {}, h("legend", { text: t("orientation.label") }), h("div", { class: "options" },
          choice("radio", "orientation", "landscape", true, t("orientation.landscape"), ""),
          choice("radio", "orientation", "portrait", false, t("orientation.portrait"), t("orientation.portraitHelp"), { disabled: true }))),
        h("fieldset", {}, h("legend", { text: t("pageSize.label") }), h("div", { class: "options" },
          OPTIONS.pageSize.map((value) => choice("radio", "pageSize", value, config.pageSize === value, t(`pageSize.${value}`), "",
            { onchange: () => change("pageSize", value) })),
          choice("radio", "pageSize", "a3", false, t("pageSize.a3"), t("pageSize.a3Help"), { disabled: true }))),
        radios("pages", OPTIONS.pages, "pages", {
          label: (v) => (v === "auto" || v === "other" ? t(`pages.${v}`) : v), help: (v) => (v === "auto" ? t("pages.autoHelp") : ""), note: t("pages.help")
        }),
        config.pages === "other" ? textField("pagesOther", t("pages.otherPrompt"), { required: true }) : null,
        radios("cover", OPTIONS.cover, "cover", { visual: true, image: (v) => (v === "auto" ? null : `assets/cover-${v}.${v === "type" ? "png" : "jpg"}`) })
      ];
    },
    structure() {
      return [checks("structure", OPTIONS.structure, "structure", { locked: "analysis", help: (v) => (v === "analysis" ? t("structure.analysisHelp") : "") })];
    },
    analytics() {
      return [checks("analytics", OPTIONS.analytics, "analytics", { help: (v) => t(`analytics.${v}Help`) })];
    },
    imagery() {
      return [
        radios("photography", OPTIONS.photography, "photography", { help: (v) => t(`photography.${v}Help`) }),
        config.photography !== "none" ? radios("photoPreference", OPTIONS.photoPreference, "preference", { note: t("preference.help") }) : null
      ];
    },
    deliverables() {
      return [checks("deliverables", OPTIONS.deliverables, "deliverables", { help: (v) => t(`deliverables.${v}Help`) })];
    },
    samples() {
      return [
        dropZone("samples", t("samples.drop"), t("samples.formats"), "image/png,image/jpeg,image/webp", true, addSamples),
        h("ul", { class: "thumbs" }, files.samples.map((item, index) => h("li", {},
          h("img", { src: item.url, alt: "" }),
          h("div", {}, h("b", { class: "ref", text: imageId(index) }), h("div", { class: "name", text: item.name }),
            h("label", {}, h("span", { class: "sr-only", text: `${t("samples.purpose")}: ${imageId(index)}, ${item.name}` }),
              h("select", { id: `purpose-${index}`, onchange: (event) => { item.purpose = event.target.value; update(); } },
                OPTIONS.purpose.map((p) => h("option", { value: p, text: t(`samples.${p}`), selected: item.purpose === p }))))),
          h("button", { type: "button", text: t("samples.remove"), "aria-label": `${t("samples.remove")}: ${imageId(index)}, ${item.name}`, onclick: () => removeSample(index) })))),
        files.samples.length ? h("p", { class: "help", text: t("samples.order") }) : null,
        textField("sampleNotes", `${t("samples.notes")} (${t("optional")})`, { area: true })
      ];
    },
    colors() {
      const out = [h("p", { class: "check" }, h("label", {}, h("input", { type: "checkbox", id: "useColors", checked: config.useColors, onchange: (event) => change("useColors", event.target.checked) }),
        " ", h("span", { text: t("colors.use") })))];
      if (config.useColors) {
        out.push(
          h("div", { class: "swatch-row" }, ["primary", "secondary", "accent"].map((role) => h("label", { for: `${role}-hex` }, h("span", { text: t(`colors.${role}`) }),
            h("span", { class: "pair" },
              h("input", { type: "color", id: `${role}-pick`, value: HEX.test(config[role]) ? config[role] : "#000000", "aria-label": t(`colors.${role}`),
                oninput: (event) => { config[role] = event.target.value; $(`#${role}-hex`).value = event.target.value; paintMock(); update(); } }),
              h("input", { type: "text", id: `${role}-hex`, value: config[role], maxLength: 7, spellcheck: false,
                oninput: (event) => { config[role] = event.target.value.trim(); if (HEX.test(config[role])) { $(`#${role}-pick`).value = config[role]; paintMock(); } update(); } }))))),
          h("fieldset", {}, h("legend", { text: t("colors.presets") }), h("div", { class: "palettes" }, Object.entries(PALETTES).map(([name, values]) =>
            h("button", { type: "button", onclick: () => { [config.primary, config.secondary, config.accent] = values; render(); } },
              values.map((color) => swatch(color)), h("span", { text: t(`colors.${name}`) }))))),
          h("p", { class: "help", text: t("colors.preview") }), mock(),
          h("p", { class: "help", text: t("colors.note") }));
      }
      out.push(textField("manual", `${t("colors.manual")} (${t("optional")})`, { area: true }));
      return out;
    },
    logo() {
      const logo = files.logo;
      const out = [dropZone("logo", t("logo.choose"), t("logo.formats"), ".png,.svg,image/png,image/svg+xml", false, setLogo)];
      if (logo) {
        out.push(h("ul", { class: "thumbs" }, h("li", {}, h("img", { src: logo.url, alt: "" }), h("div", { class: "name", text: logo.name }),
          h("button", { type: "button", id: "remove-logo", text: t("logo.remove"), onclick: removeLogo }))));
        out.push(h("p", {}, h("button", { type: "button", id: "suggest", text: t("logo.suggest"), onclick: suggestColours })));
        if (suggested.length) {
          out.push(h("div", { class: "palettes" }, suggested.map((color) => h("span", { class: "actions" }, swatch(color), h("code", { text: color }),
            ["Primary", "Secondary", "Accent"].map((role) => h("button", { type: "button", text: t(`logo.use${role}`), "aria-label": `${t(`logo.use${role}`)} ${color}`,
              onclick: () => { config[role.toLowerCase()] = color; config.useColors = true; render(); } }))))));
        }
      }
      out.push(radios("logoPlacement", OPTIONS.logoPlacement, "placement", { help: (v) => (v === "all" ? t("placement.allHelp") : "") }));
      if (logo) out.push(h("p", { class: "help", text: t("logo.preview") }), mock());
      return out;
    },
    comments() {
      return [textField("title", `${t("title")} (${t("optional")})`), textField("comments", t("comments"), { area: true, rows: 9, help: t("commentsHelp") })];
    }
  };

  function swatch(color) {
    const dot = h("span", { class: "dot", "aria-hidden": "true" });
    dot.style.backgroundColor = color;
    return dot;
  }

  function mock() {
    const el = h("div", { class: "mock", id: "mock", "data-size": config.pageSize, "aria-hidden": "true" },
      h("div", { class: "rule" }), h("div", { class: "title", text: config.title || "Informe de gestión" }),
      h("div", { class: "bars" }, [40, 55, 48, 70, 86].map((height, index) => {
        const bar = h("span", {});
        bar.style.height = `${height}%`;
        bar.dataset.role = index === 4 ? "accent" : "secondary";
        return bar;
      })),
      h("div", { class: "foot" }, files.logo ? h("img", { src: files.logo.url, alt: "" }) : h("span", { text: config.organisation || "Organización" }), h("span", { text: "1 / 8" })));
    paintMock(el);
    return el;
  }

  function paintMock(el = $("#mock")) {
    if (!el) return;
    const colour = (role) => (config.useColors && HEX.test(config[role]) ? config[role] : PALETTES.navy[["primary", "secondary", "accent"].indexOf(role)]);
    el.querySelector(".rule").style.backgroundColor = colour("primary");
    el.querySelector(".title").style.color = colour("primary");
    for (const bar of el.querySelectorAll(".bars span")) bar.style.backgroundColor = colour(bar.dataset.role);
  }

  /* ---------- files (never leave the browser) ---------- */

  function dropZone(id, label, help, accept, multiple, handler) {
    const input = h("input", { type: "file", id: `${id}-input`, accept, multiple, onchange: (event) => { handler([...event.target.files]); event.target.value = ""; } });
    return h("label", {
      class: "drop", for: `${id}-input`,
      ondragover: (event) => { event.preventDefault(); event.currentTarget.classList.add("over"); },
      ondragleave: (event) => event.currentTarget.classList.remove("over"),
      ondrop: (event) => { event.preventDefault(); event.currentTarget.classList.remove("over"); handler([...event.dataTransfer.files]); }
    }, h("b", { text: label }), h("div", { class: "help", text: help }), input);
  }

  /* The prompt names attached images by their position, never by file name. */
  const imageId = (index) => t("samples.ref", { n: index + 1 });

  /* Resolves to the size of the image, or null when the content is not the declared type or cannot be decoded. */
  async function imageSize(file, type) {
    try {
      if (type === "image/svg+xml") {                    // the <img> decoder never runs scripts or loads references
        return await new Promise((resolve) => {
          const url = URL.createObjectURL(new Blob([file], { type }));
          const image = new Image();
          const end = (size) => { URL.revokeObjectURL(url); resolve(size); };
          image.onload = () => end({ width: image.naturalWidth, height: image.naturalHeight });
          image.onerror = () => end(null);
          image.src = url;
        });
      }
      const head = String.fromCharCode(...new Uint8Array(await file.slice(0, 12).arrayBuffer()));
      if (!SIGNATURES[type].test(head)) return null;
      const bitmap = await createImageBitmap(file);      // unlike <img>, it also rejects truncated files
      const size = { width: bitmap.width, height: bitmap.height };
      bitmap.close();
      return size;
    } catch (error) {
      return null;
    }
  }

  /* While a file is being checked the body says so (the tests wait for it). */
  function checking(delta) {
    const count = Number(document.body.dataset.checking || 0) + delta;
    if (count) document.body.dataset.checking = count; else delete document.body.dataset.checking;
  }

  function addSamples(list) {
    const target = files;
    checking(1);
    pending = pending.then(async () => {
      target.skipped = false;
      for (const file of list) {
        const readable = Object.prototype.hasOwnProperty.call(SIGNATURES, file.type) && file.size <= MAX_FILE && await imageSize(file, file.type);
        if (files !== target) return;                    // reset while checking
        if (!readable || target.samples.length >= 20) { target.skipped = true; continue; }
        target.samples.push({ name: file.name, url: URL.createObjectURL(file), purpose: "inspiration" });
      }
      render();
    }).catch(() => { target.skipped = true; render(); }).finally(() => checking(-1));   // the queue must not stay broken
  }

  function removeSample(index) {
    URL.revokeObjectURL(files.samples[index].url);
    files.samples.splice(index, 1);
    files.skipped = false;
    render();
  }

  function removeLogo() {
    if (files.logo) URL.revokeObjectURL(files.logo.url);
    files.logo = null;
    files.logoRejected = "";
    logoTurn += 1;                                       // a logo still being checked is dropped
    suggested = [];
    render();
  }

  async function setLogo(list) {
    const file = list[0];
    if (!file) return;
    removeLogo();
    const target = files;
    const turn = logoTurn;
    const kind = /\.svg$/i.test(file.name) ? "svg" : /\.png$/i.test(file.name) ? "png" : "";
    if (!kind) { target.logoRejected = "logoFormat"; render(); return; }
    const type = kind === "svg" ? "image/svg+xml" : "image/png";
    checking(1);
    try {
      const size = file.size <= MAX_FILE && await imageSize(file, type);
      const active = size && kind === "svg" && file.size <= CAP.limits.logoSvgKiB * 1024
        && /<(script|text|style|foreignObject|image|use|a)\b|<!ENTITY|<!\[CDATA|\son\w+\s*=|href\s*=|url\((?!#)/i.test(await file.text());
      if (files !== target || turn !== logoTurn) return;
      if (!size) target.logoRejected = "logoContent";
      else target.logo = { name: file.name, url: URL.createObjectURL(new Blob([file], { type })), kind, size: file.size,
                           ratio: size.width && size.height ? size.width / size.height : 1, active: !!active };
      render();
    } finally {
      checking(-1);
    }
  }

  function suggestColours() {
    const image = new Image();
    image.onload = () => {
      try {
        const canvas = h("canvas", { width: 96, height: 96 });
        const context = canvas.getContext("2d", { willReadFrequently: true });
        context.drawImage(image, 0, 0, 96, 96);
        const data = context.getImageData(0, 0, 96, 96).data;
        const count = new Map();
        for (let i = 0; i < data.length; i += 4) {
          const [r, g, b, a] = [data[i], data[i + 1], data[i + 2], data[i + 3]];
          if (a < 220 || Math.min(r, g, b) > 232 || Math.max(r, g, b) < 18) continue;
          const key = [r, g, b].map((v) => v >> 4).join(",");
          const entry = count.get(key) || { n: 0, r: 0, g: 0, b: 0 };
          entry.n += 1; entry.r += r; entry.g += g; entry.b += b;
          count.set(key, entry);
        }
        const picked = [];
        for (const e of [...count.values()].sort((x, y) => y.n - x.n)) {
          const rgb = [e.r, e.g, e.b].map((v) => Math.round(v / e.n));
          if (picked.every((p) => Math.hypot(p[0] - rgb[0], p[1] - rgb[1], p[2] - rgb[2]) > 60)) picked.push(rgb);
          if (picked.length === 3) break;
        }
        suggested = picked.map((rgb) => `#${rgb.map((v) => v.toString(16).padStart(2, "0")).join("")}`);
        render();
        if (!suggested.length) announce("#copy-status", t("logo.suggestNone"));
      } catch (error) {
        announce("#copy-status", t("logo.suggestFail"));
      }
    };
    image.onerror = () => announce("#copy-status", t("logo.suggestFail"));
    image.src = files.logo.url;
  }

  /* ---------- validation ---------- */

  function contrastOnWhite(hex) {
    const channel = (i) => {
      const value = parseInt(hex.slice(i, i + 2), 16) / 255;
      return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    };
    return 1.05 / (0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5) + 0.05);
  }

  function validate() {
    const found = [];
    const add = (level, step, key, vars) => found.push({ level, step, key, vars });
    const c = config;
    if (!c.industry) add("info", "context", "industry");
    if (c.industry === "other" && !c.industryOther.trim()) add("error", "context", "industryOther");
    if (!c.audience) add("info", "context", "audience");
    if (c.audience === "other" && !c.audienceOther.trim()) add("error", "context", "audienceOther");
    if (!c.inputs.length) add("info", "context", "inputs");
    if (c.inputs.some((v) => ["pdf", "images", "text"].includes(v))) add("info", "context", "transcribed");
    if (c.entities === "many") add("error", "context", "entitiesMany");

    let pages = c.pages === "auto" || c.pages === "other" ? null : Number(c.pages);
    if (c.pages === "other") {
      const numbers = (c.pagesOther.match(/\d+/g) || []).map(Number).filter((n) => n < 1900 || n > 2099);
      if (!c.pagesOther.trim()) add("error", "style", "pagesOther");
      else if (numbers.some((n) => n > CAP.limits.maxContentPages)) add("error", "style", "pagesMax");
      else if (numbers.some((n) => n < 1)) add("error", "style", "pagesZero");
      else {
        add("info", "style", "pagesText");
        if (/^\s*\d+\s*$/.test(c.pagesOther)) pages = numbers[0];
      }
    }
    if (pages !== null && pages <= 4 && c.analytics.length >= 5) add("warning", "style", "pagesFew");
    if (pages !== null && pages >= 12 && c.analytics.length <= 2) add("warning", "style", "pagesMany");

    const periods = c.periods;
    const below = (list) => list.includes(periods);
    const wants = (name) => has(c.analytics, name);
    if (periods === "2" && ["series", "anomalies", "seasonality", "projection", "correlation"].some(wants)) add("error", "analytics", "seriesTwo");
    else {
      if (wants("series") && below(["3-4"])) add("warning", "analytics", "trendShort");
      if (wants("anomalies") && below(["3-4", "5-7", "8"])) add("warning", "analytics", "anomaliesShort");
      if (wants("projection") && below(["3-4", "5-7"])) add("warning", "analytics", "projectionShort");
      if (wants("correlation") && below(["3-4", "5-7"])) add("warning", "analytics", "correlationShort");
      if (wants("seasonality") && !below(["36+", "unknown", "9-35"])) add("warning", "analytics", "seasonalityShort");
      if (wants("seasonality") && periods === "9-35") add("info", "analytics", "seasonalityShort");
      if (periods === "unknown" && ["anomalies", "seasonality", "projection", "correlation"].some(wants)) add("info", "analytics", "periodsUnknown");
    }
    if (wants("distribution") && c.entities === "one") add("error", "analytics", "distributionOne");

    if (c.photography === "none" && (c.cover === "full" || c.cover === "split")) add("error", "style", "coverImage");
    if (!has(c.structure, "cover") && c.cover !== "auto") add("warning", "style", "coverOff");
    if (!c.deliverables.length) add("error", "deliverables", "deliverables");
    else if (!has(c.deliverables, "review")) add("info", "deliverables", "noReview");

    if (files.skipped) add("warning", "samples", "sampleType");
    if (c.useColors) {
      if (!["primary", "secondary", "accent"].every((role) => HEX.test(c[role]))) add("error", "colors", "hex");
      else {
        const primary = contrastOnWhite(c.primary);
        const accent = contrastOnWhite(c.accent);
        if (primary < 4.5) add("warning", "colors", "contrastPrimary", { ratio: primary.toFixed(1) });
        if (accent < 3) add("warning", "colors", "contrastAccent", { ratio: accent.toFixed(1) });
      }
    }
    if (files.logoRejected) add("warning", "logo", files.logoRejected);
    const logo = files.logo;
    if (logo) {
      if (/[<>"|?*%]|^[A-Za-z][A-Za-z0-9+.-]*:/.test(logo.name)) add("error", "logo", "logoName");   // the engine refuses these
      if (logo.size > (logo.kind === "png" ? CAP.limits.logoPngKiB : CAP.limits.logoSvgKiB) * 1024) add("error", "logo", "logoBig");
      if (logo.ratio > CAP.limits.maxLogoRatio || logo.ratio < 1 / CAP.limits.maxLogoRatio) add("error", "logo", "logoRatio");
      if (logo.active) add("warning", "logo", "logoActive");
      if (!has(c.structure, "cover") && !has(c.structure, "back")) add("warning", "logo", "logoCover");
    }
    if (c.logoPlacement === "coverBack" && !has(c.structure, "back")) add("warning", "logo", "logoNoBack");
    if (c.logoPlacement === "all") add("warning", "logo", "logoAll");
    if (/(approve|aprob|aprueb|skip|omit|ignore|sin revis|no review)/i.test(c.comments)) add("info", "comments", "rulesStay");
    return found;
  }

  /* ---------- prompt ---------- */

  function engineRequest() {
    const c = config;
    const audiences = { board: "la gerencia y el directorio", technical: "el equipo técnico", clients: "clientes", public: "el público general",
                        committee: "el comité de administración", investors: "inversionistas" };
    let first = "Necesito un informe";
    if (audiences[c.audience]) first += ` para ${audiences[c.audience]}`;
    first += c.pageSize === "letter" ? ", en tamaño carta horizontal" : ", en A4 horizontal";
    const pages = c.pages === "other" ? (/^\s*\d+\s*$/.test(c.pagesOther) ? c.pagesOther.trim() : "") : c.pages === "auto" ? "" : c.pages;
    if (pages) first += `, con ${pages} páginas de contenido`;
    const part = (name, word) => (has(c.structure, name) ? `Con ${word}.` : `Sin ${word}.`);
    const style = { premium: "Gráficos premium.", editorial: "Gráficos sobrios.", classic: "Gráficos clásicos." }[c.style];
    const images = c.photography === "none" ? "Sin fotografías."
      : { institucional: "Fotografía institucional.", premium: "Fotografías en la mayoría de las páginas.", visual: "Fotografías en todas las páginas." }[c.photoPreference];
    // Free text travels between «…», without inner quotes or line breaks: the engine never reads it as an order.
    const delimited = (label, value) => {
      const clean = value.replace(/[«»]/g, " ").replace(/\s+/g, " ").trim();
      return clean ? `${label}: «${clean}».` : "";
    };
    return [`${first}.`, part("cover", "portada"), part("contents", "índice"), part("back", "contraportada"), style, images,
            delimited("Titulo", c.title),   // without accent: earlier engines only read "Titulo:"
            delimited("Organización emisora", c.organisation), delimited("Entidad foco", c.entity)].filter(Boolean).join(" ");
  }

  function identityProfile() {
    const c = config;
    const profile = { identity_version: "0.1" };
    if (c.organisation.trim()) profile.organization = { name: c.organisation.trim() };
    if (files.logo) profile.logo = { path: files.logo.name, alt: c.organisation.trim() || "Logotipo" };
    if (c.useColors) profile.colors = { primary: c.primary, secondary: c.secondary, accent: c.accent };
    if (!profile.logo && !profile.colors) return null;
    profile.brand = { treatment: "restrained" };
    return JSON.stringify(profile, null, 1);
  }

  function buildPrompt() {
    const c = config;
    const p = t("prompt");
    const out = [p.intro, ""];
    const section = (title) => out.push("", `## ${title}`);
    const item = (label, value) => out.push(`- ${label}: ${value}`);
    const named = (group, value, other) => (value === "other" ? other.trim() : value ? t(`${group}.${value}`) : "");
    const oneLine = (text) => text.replace(/\s+/g, " ").trim();

    section(p.context);
    if (c.industry) item(p.industry, oneLine(named("industry", c.industry, c.industryOther)));
    if (c.audience) item(p.audience, oneLine(named("audience", c.audience, c.audienceOther)));
    item(p.organisation, oneLine(c.organisation) || p.askMe);
    if (oneLine(c.entity)) item(p.entity, oneLine(c.entity));
    if (oneLine(c.organisation) || oneLine(c.entity)) out.push(`- ${p.confirmNames}`);
    if (c.inputs.length) item(p.data, c.inputs.map((v) => t(`inputs.${v}`)).join("; "));
    if (c.periods !== "unknown") item(p.periods, t("periods")[c.periods]);
    if (c.entities !== "unknown") item(p.entities, t(`entities.${c.entities}`));

    section(p.build);
    out.push(`- ${p.language}`, `- ${c.pageSize === "letter" ? p.formatLetter : p.format}`);
    item(p.style, t(`style.${c.style}`));
    out.push(`- ${c.pages === "auto" ? p.pagesAuto : t("prompt.pages", { value: c.pages === "other" ? oneLine(c.pagesOther) : c.pages })}`);
    item(p.parts, c.structure.map((v) => t(`structure.${v}`)).join(", "));
    const missing = OPTIONS.structure.filter((v) => !has(c.structure, v));
    if (missing.length) item(p.without, missing.map((v) => t(`structure.${v}`)).join(", "));
    if (has(c.structure, "cover") && c.cover !== "auto") item(p.cover, `${t(`cover.${c.cover}`)} (cover.style: "${c.cover}")`);
    if (c.title.trim()) item(p.title, oneLine(c.title));

    if (c.analytics.length) {
      section(p.analysis);
      out.push(...c.analytics.map((v) => `- ${t(`analytics.${v}`)}`), p.analysisNote);
    }

    section(p.imagery);
    if (c.photography === "none") out.push(p.imageryNone);
    else out.push(t(`prompt.${c.photography === "agent" ? "imageryAgent" : "imageryLibrary"}`, { preference: t(`preference.${c.photoPreference}`) }));

    const profile = identityProfile();
    if (profile || c.manual.trim() || c.logoPlacement !== "auto") {
      section(p.identity);
      if (profile) out.push(p.identityFile, "```json", profile, "```");
      if (c.logoPlacement !== "auto") out.push(c.logoPlacement === "all" ? p.placementAll : `${p.placement}: ${t(`placement.${c.logoPlacement}`)}.`);
      if (c.manual.trim()) out.push(`${p.manual}:`, quote(c.manual));
    }

    if (files.samples.length) {
      section(p.samples);
      out.push(...files.samples.map((s, index) => `- ${imageId(index)} — ${t(`samples.${s.purpose}`)}`), p.samplesNote);
      if (c.sampleNotes.trim()) out.push(quote(c.sampleNotes));
    }

    section(p.deliverables);
    out.push(...c.deliverables.map((v) => `- ${t(`deliverables.${v}`)}`));
    if (!has(c.deliverables, "review")) out.push(p.noReview);

    if (c.comments.trim()) {
      section(p.notes);
      out.push(quote(c.comments));
    }

    section(p.request);
    out.push(p.requestNote, "```text", engineRequest(), "```");

    section(p.rules);
    out.push(...p.ruleList.map((rule, index) => `${index + 1}. ${rule}`));
    return `${out.join("\n").replace(/\n{3,}/g, "\n\n")}\n`;
  }

  /* Free text is quoted line by line so that it cannot pose as a section of the prompt. */
  function quote(text) {
    return text.trim().split(/\r?\n/).map((line) => `> ${line}`).join("\n");
  }

  /* ---------- configuration file ---------- */

  function exportedConfig(withNames) {
    const data = { format: "cer-prompt-config", version: 1, catalogVersion: CAP.catalogVersion, config: { ...config } };
    if (withNames) data.files = { samples: files.samples.map((s) => ({ name: s.name, purpose: s.purpose })), logo: files.logo ? files.logo.name : null };
    return JSON.stringify(data, null, 1);
  }

  function importedConfig(text) {
    const data = JSON.parse(text);
    if (!data || data.format !== "cer-prompt-config" || data.version !== 1 || typeof data.config !== "object" || data.config === null) throw new Error("format");
    const base = fresh();
    let ignored = 0;
    for (const [key, value] of Object.entries(data.config)) {
      if (!Object.prototype.hasOwnProperty.call(base, key)) { ignored += 1; continue; }
      const list = OPTIONS[key];
      if (Array.isArray(base[key])) {
        if (!Array.isArray(value)) { ignored += 1; continue; }
        const clean = list.filter((v) => value.includes(v));
        ignored += value.length - clean.length;
        base[key] = key === "structure" && !clean.includes("analysis") ? OPTIONS.structure.filter((v) => v === "analysis" || clean.includes(v)) : clean;
      } else if (typeof value !== typeof base[key]) ignored += 1;
      else if (list) { if (list.includes(value) || value === base[key]) base[key] = value; else ignored += 1; }
      else if (typeof value === "boolean") base[key] = value;
      else if (["primary", "secondary", "accent"].includes(key)) { if (HEX.test(value)) base[key] = value; else ignored += 1; }
      else base[key] = value.slice(0, TEXT_LIMITS[key]);
    }
    return { config: base, ignored };
  }

  function download(name, content, type) {
    const url = URL.createObjectURL(new Blob([content], { type }));
    const link = h("a", { href: url, download: name });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const plainText = (markdown) => markdown.replace(/^## (.*)$/gm, (m, title) => title.toUpperCase()).replace(/^```\w*\n/gm, "").replace(/^```$\n?/gm, "");

  function announce(selector, message) {
    $(selector).textContent = message;
  }

  /* ---------- render ---------- */

  function applyTemplate(id) {
    const template = TEMPLATES.find((tpl) => tpl.id === id);
    if (!template) return;
    const ownNotes = config.comments.trim() && !TEMPLATES.some((tpl) => Object.values(tpl.comments).includes(config.comments));
    Object.assign(config, {
      industry: template.industry, audience: template.audience, pages: template.pages, analytics: [...template.analytics],
      structure: OPTIONS.structure.filter((v) => v === "analysis" || template.structure.includes(v)), comments: ownNotes ? config.comments : template.comments[ui.lang]
    });
    render();
  }

  function goTo(step) {
    if (!visibleSteps().includes(step)) ui.mode = "advanced";
    ui.step = step;
    render();
    $("#step").focus();
    $("#step").scrollIntoView({ block: "start" });
  }

  function update() {
    const found = validate();
    const blocked = found.some((m) => m.level === "error");
    const prompt = buildPrompt();
    if ($("#prompt").value !== prompt) announce("#copy-status", "");
    $("#prompt").value = prompt;
    for (const id of ["#copy", "#export-md", "#export-txt"]) $(id).disabled = blocked;
    const errors = found.filter((m) => m.level === "error").length;
    if ($("#to-preview")) $("#to-preview").textContent = errors ? `${t("preview.title")} (${errors} !)` : t("preview.title");
    const order = { error: 0, warning: 1, info: 2 };
    const list = h("ul", { class: "messages-list" }, found.sort((a, b) => order[a.level] - order[b.level]).map((m) =>
      h("li", { class: m.level }, t(`msg.${m.key}`, m.vars),
        m.step !== ui.step ? h("button", { type: "button", text: t("msg.goTo"), "aria-label": `${t("msg.goTo")}: ${t(`steps.${m.step}`)}`, onclick: () => goTo(m.step) }) : null)));
    const messages = $("#messages");
    const signature = JSON.stringify([ui.lang, ui.step, found.map((m) => [m.key, m.vars])]);
    if (messages.dataset.signature !== signature) {
      messages.dataset.signature = signature;
      messages.replaceChildren(list, blocked ? h("p", { class: "note", text: t("preview.blocked") }) : "");
    }
    const check = [];
    check.push(config.inputs.length ? t("checklist.data", { formats: config.inputs.map((v) => t(`inputs.${v}`)).join(", ") }) : t("checklist.dataAny"));
    if (files.logo) check.push(t("checklist.logo", { name: files.logo.name }));
    else if (config.logoPlacement !== "auto") check.push(t("checklist.logoNamed"));
    files.samples.forEach((s, index) => check.push(t("checklist.sample", { id: imageId(index), name: s.name, purpose: t(`samples.${s.purpose}`) })));
    if (config.photography === "library") check.push(t("checklist.images"));
    if (config.manual.trim()) check.push(t("checklist.manual"));
    check.push(t("checklist.privacy"));
    $("#checklist").replaceChildren(...check.map((text) => h("li", { text })));
  }

  function render() {
    const active = document.activeElement;
    const focusId = active && active.id;
    const caret = active && typeof active.selectionStart === "number" ? [active.selectionStart, active.selectionEnd] : null;
    const steps = visibleSteps();
    if (!steps.includes(ui.step)) ui.step = steps[0];
    const position = steps.indexOf(ui.step);

    document.documentElement.lang = ui.lang;
    document.title = `${t("appTitle")} · Corporate Editorial Reports`;
    for (const el of document.querySelectorAll("[data-t]")) el.textContent = t(el.dataset.t);
    for (const el of document.querySelectorAll("[data-label]")) el.setAttribute("aria-label", t(el.dataset.label));
    for (const button of document.querySelectorAll("[data-mode]")) button.setAttribute("aria-pressed", String(button.dataset.mode === ui.mode));
    $("#ui-lang").value = ui.lang;
    $("#docs-link").setAttribute("href", ui.lang === "es" ? "../es.html" : "../index.html");
    $("#theme").textContent = t(`theme${ui.theme[0].toUpperCase()}${ui.theme.slice(1)}`);
    if (ui.theme === "auto") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = ui.theme;

    $("#progress").value = Math.round(((position + 1) / steps.length) * 100);
    $("#step-list").replaceChildren(...steps.map((step, index) => h("li", {},
      h("button", { type: "button", id: `nav-${step}`, "aria-current": step === ui.step ? "step" : null, "aria-label": `${index + 1}. ${t(`steps.${step}`)}`, onclick: () => goTo(step) },
        h("span", { class: "num", text: String(index + 1).padStart(2, "0") }), h("span", { class: "label", text: t(`steps.${step}`) })))));

    $("#step").replaceChildren(
      h("h2", { text: t(`steps.${ui.step}`) }), h("p", { class: "lead", text: t(`leads.${ui.step}`) }),
      ...RENDER[ui.step]().filter(Boolean),
      h("div", { class: "nav" },
        h("button", { type: "button", id: "prev", text: t("prev"), disabled: position === 0, onclick: () => goTo(steps[position - 1]) }),
        h("button", { type: "button", id: "to-preview", class: "to-preview", onclick: () => { $("#preview-title").scrollIntoView({ block: "start" }); $("#prompt").focus({ preventScroll: true }); } }),
        h("button", { type: "button", id: "next", class: "primary", text: t("next"), disabled: position === steps.length - 1, onclick: () => goTo(steps[position + 1]) })));
    const list = $("#step-list");
    if (list.scrollWidth > list.clientWidth) list.scrollLeft += list.querySelector("[aria-current]").getBoundingClientRect().left - list.getBoundingClientRect().left - 8;
    update();
    if (focusId) {
      const again = document.getElementById(focusId);
      if (again) {
        again.focus({ preventScroll: true });
        if (caret && typeof again.setSelectionRange === "function" && /^(text|textarea)$/.test(again.type)) again.setSelectionRange(...caret);
      }
    }
  }

  /* ---------- global events ---------- */

  for (const button of document.querySelectorAll("[data-mode]")) button.addEventListener("click", () => { ui.mode = button.dataset.mode; render(); });
  $("#ui-lang").addEventListener("change", (event) => { ui.lang = event.target.value; render(); });
  $("#theme").addEventListener("click", () => { ui.theme = { auto: "light", light: "dark", dark: "auto" }[ui.theme]; render(); });
  $("#reset").addEventListener("click", () => {
    if (!window.confirm(t("resetConfirm"))) return;
    for (const s of files.samples) URL.revokeObjectURL(s.url);
    if (files.logo) URL.revokeObjectURL(files.logo.url);
    config = fresh();
    files = noFiles();
    suggested = [];
    ui.step = "context";
    ui.template = "";
    for (const id of ["#copy-status", "#config-status"]) announce(id, "");
    render();
  });
  $("#copy").addEventListener("click", async () => {
    const area = $("#prompt");
    try {
      await navigator.clipboard.writeText(area.value);
      announce("#copy-status", t("preview.copied"));
    } catch (error) {
      area.select();
      announce("#copy-status", document.execCommand("copy") ? t("preview.copied") : t("preview.copyFail"));
    }
  });
  $("#export-md").addEventListener("click", () => download("report-prompt.md", buildPrompt(), "text/markdown;charset=utf-8"));
  $("#export-txt").addEventListener("click", () => download("report-prompt.txt", plainText(buildPrompt()), "text/plain;charset=utf-8"));
  $("#export-json").addEventListener("click", () => {
    const withNames = $("#export-names").checked;
    download("report-config.json", exportedConfig(withNames), "application/json");
    announce("#config-status", t(withNames ? "config.exportedNames" : "config.exported"));
  });
  $("#import-json").addEventListener("click", () => $("#import-file").click());
  $("#import-file").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    try {
      if (file.size > 100 * 1024) throw new Error("size");
      const result = importedConfig(await file.text());
      config = result.config;
      render();
      announce("#config-status", result.ignored ? t("config.ignored", { n: result.ignored }) : t("config.imported"));
    } catch (error) {
      announce("#config-status", t("config.bad"));
    }
  });
  window.addEventListener("dragover", (event) => event.preventDefault());
  window.addEventListener("drop", (event) => event.preventDefault());

  render();
})();
