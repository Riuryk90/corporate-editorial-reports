#!/usr/bin/env python3
"""Orquestador JSON → FUNC-02 → FUNC-03 → FUNC-04 → HTML multipágina (FUNC-05.1).

**[PROPUESTO] · preliminar.** Primera herramienta del repositorio que **escribe
archivos**: solo dentro del directorio `--out` y solo estos tres:

- `layout-plan.json`   plan de maquetación (función pura de FUNC-04);
- `report.html`        informe HTML multipágina determinista;
- `build-report.json`  resultado de la construcción (PASS/FAIL/BLOCKED/NOT_TESTED/N/A).

No genera PDF (FUNC-05.2), no abre la red, no abre los localizadores de las
fuentes, no instala nada y **no aprueba informes**: un código de salida `0`
significa «HTML generado», no «informe aprobado».

Las etapas existentes se invocan como **subprocesos** (`validate_input.py`,
`evidence_ledger.py`, `editorial_composer.py`): sus interfaces no se alteran.

Códigos de salida (mismos que FUNC-02/03/04):
  0  HTML generado (no significa aprobado);
  1  con --strict, generado pero con advertencias o acciones pendientes; o (siempre) el HTML no conserva el modelo
     (`status: integrity_failed`, informe no válido);
  2  entrada inválida o no maquetable (no se escribe nada);
  3  error de lectura o de uso (archivo ilegible, `--out` no vacío, argumentos);
  4  error interno (defecto; sin trazas ni datos de entrada).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:  # con `python -I` el directorio del script no entra en sys.path
    sys.path.insert(0, _HERE)

import identity as identity_mod  # noqa: E402
import layout_html  # noqa: E402
import coherence as coherence_mod  # noqa: E402
import number_policy  # noqa: E402
import date_check  # noqa: E402
import layout_plan  # noqa: E402
import editorial as editorial_mod  # noqa: E402
import photo as photo_mod  # noqa: E402
import benchmark as benchmark_mod  # noqa: E402
import integrity as integrity_mod  # noqa: E402
import selector  # noqa: E402

BUILDER = {"name": "report-build", "version": "0.1.0", "status": "proposed"}
OUTPUT_NAMES = ("layout-plan.json", "report.html", "build-report.json")
MAX_INPUT_BYTES = 1024 * 1024
STAGE_TIMEOUT_S = 120


class _Exit(Exception):
    def __init__(self, code: int, payload: dict | None = None, message: str | None = None):
        super().__init__(message or "")
        self.code, self.payload, self.message = code, payload, message


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # política B: uso incorrecto → 3
        sys.stderr.write(f"Uso incorrecto: {message}\n")
        raise SystemExit(3)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _run_stage(script: str, args: list, data: bytes) -> tuple:
    cmd = [sys.executable, "-I", "-B", "-X", "utf8", os.path.join(_HERE, script)] + args
    try:
        proc = subprocess.run(cmd, input=data, capture_output=True, timeout=STAGE_TIMEOUT_S, check=False)
    except (OSError, subprocess.SubprocessError):
        raise _Exit(3, message=f"No se pudo ejecutar la etapa {script}.")
    out = proc.stdout.decode("utf-8", errors="replace")
    return proc.returncode, out


def _stage_json(code: int, out: str, stage: str) -> dict:
    if code in (3, 4) or code not in (0, 1, 2):
        raise _Exit(code if code in (3, 4) else 4, message=f"La etapa {stage} terminó con código {code}.")
    try:
        parsed = json.loads(out)
    except ValueError:
        raise _Exit(4, message=f"La etapa {stage} no devolvió JSON.")
    if code == 2:
        raise _Exit(2, payload={"status": "invalid_input", "stage": stage, "exit_code": 2,
                                "findings": parsed.get("findings", []) if isinstance(parsed, dict) else []})
    return parsed


def chart_advisories(sem: dict, plan: dict) -> list:
    """Avisos sobre figuras que una persona debe revisar (CER-MACRO-02 [EXPERIMENTAL]). No cambian la salida ni infieren
    polaridad, causalidad o comparabilidad: solo señalan lo que no se puede decidir automáticamente."""
    absorbed = {a["block_id"] for a in plan.get("absorbed") or []}
    out = []
    for block in (b for s in sem.get("sections") or [] for b in s["blocks"]):
        c = block.get("content") or {}
        if block["type"] != "chart_spec" or block["id"] in absorbed or c.get("suggested_type") not in ("bar", "proportional"):
            continue
        points = c.get("points") or []

        def note(code, message):
            out.append({"code": code, "block": block["id"], "message": message})

        magnitudes = [abs(float(p["value"])) for p in points if p.get("value") not in (None, "")]
        nonzero = [m for m in magnitudes if m > 0]
        if nonzero and max(nonzero) / min(nonzero) > 100:
            note("CHT-SCALE-DISPARITY", "las magnitudes difieren más de cien veces: la barra menor es casi invisible; "
                                        "la cifra figura en su etiqueta")
        stems = []
        for p in points:
            label, period = str(p.get("label") or ""), str(p.get("period") or "")
            if period and label.endswith(period):
                stems.append(label[:-len(period)].split())
        if len(points) > 1 and len(stems) == len(points) and all(stems) and len({w[0].lower() for w in stems}) == len(stems):
            note("CHT-CONFIRM-COMPARABLE", "la figura compara indicadores con nombres distintos que solo comparten la unidad: "
                                           "confirme que son comparables")
        if not c.get("total") and any(str(p.get("label") or "").strip().lower().startswith("total") for p in points):
            note("CHT-TOTAL-UNLINKED", "hay un punto rotulado «Total» junto a otros y sin vínculo de total declarado")
    return out


def _engine_suggestion(semantic: dict, editorial: str, mode: str) -> dict:
    """Si el motor clásico no puede maquetar y el candidato C sí, se dice (CER-MACRO-02). No se cambia el motor solo."""
    if editorial != "classic":
        return {}
    try:
        adapted = editorial_mod.adapt_figures(semantic, "candidate-c")
        if layout_plan.has_errors(editorial_mod.build_plan(adapted, "candidate-c", None, mode)):
            return {}
    except layout_plan.LayoutError:
        return {}
    return {"suggestion": "El motor clásico no admite este contenido; el estilo experimental «--editorial candidate-c» sí puede "
                          "maquetarlo. El motor no se cambia automáticamente: decídalo usted."}


def build(input_bytes: bytes, directives_bytes: bytes | None, directives_path: str | None,
          presentation_bytes: bytes | None = None, identity_path: str | None = None,
          editorial: str = "classic", photos_path: str | None = None, benchmark_path: str | None = None,
          selection_bytes: bytes | None = None) -> dict:
    """Ejecuta la cadena completa en memoria y devuelve todos los artefactos."""
    dargs = ["--directives", directives_path] if directives_path else []
    presentation = number_policy.default_presentation()
    if presentation_bytes is not None:  # FUNC-05.6: presentación (modo, decimales, fecha/versión); no es contrato ni directiva FUNC-04
        try:
            presentation = number_policy.parse_presentation(json.loads(presentation_bytes.decode("utf-8")))
        except (ValueError, UnicodeDecodeError) as exc:
            raise _Exit(3, message=f"Archivo de presentación inválido: {exc}")

    resolved_identity = None
    if identity_path is not None:  # ID-01: perfil de identidad corporativa (solo apariencia; no toca datos ni composición)
        try:
            resolved_identity = identity_mod.load_identity(identity_path)
        except identity_mod.IdentityError as exc:
            raise _Exit(2, payload={"status": "invalid_identity", "stage": "ID-01 identity", "exit_code": 2,
                                    "findings": exc.findings})
    code, out = _run_stage("validate_input.py", ["--format", "json", "-"], input_bytes)
    validation = _stage_json(code, out, "FUNC-02 validate_input")
    try:  # D-01: cronología de las fuentes solo si hay fecha de emisión explícita (nunca la de compilación)
        date_checks = date_check.check_dates(json.loads(input_bytes.decode("utf-8-sig")), presentation.chronology_date())
    except (ValueError, UnicodeDecodeError):
        date_checks = {"status": "N/A", "issue_date": presentation.chronology_date(), "findings": []}
    code, out = _run_stage("evidence_ledger.py", ["-"], input_bytes)
    ledger = _stage_json(code, out, "FUNC-03 evidence_ledger")
    code, out = _run_stage("editorial_composer.py", dargs + ["-"], input_bytes)
    semantic = _stage_json(code, out, "FUNC-04 editorial_composer")

    photoset = None
    if photos_path is not None:  # PH-01 [EXPERIMENTAL]: capa fotográfica opt-in, independiente de report-input
        if not editorial_mod.STYLES.get(editorial, {}).get("photos"):
            raise _Exit(3, message="--photos requiere un estilo editorial con soporte fotográfico (--editorial candidate-c).")
        try:
            photoset = photo_mod.load_config(photos_path, known_source_ids={s.get("id") for s in semantic.get("sources") or []},
                                             section_ids={s["id"] for s in semantic.get("sections") or []})
        except photo_mod.PhotoError as exc:
            raise _Exit(2, payload={"status": "invalid_photos", "stage": "PH-01 photos", "exit_code": 2,
                                    "findings": [{"code": exc.code, "severity": "ERROR", "message": exc.message}]})
        if photoset.has_errors():
            raise _Exit(2, payload={"status": "invalid_photos", "stage": "PH-01 photos", "exit_code": 2, "findings": photoset.findings})
    bench, layout_sem = None, semantic
    if benchmark_path is not None:  # M3 [EXPERIMENTAL]: benchmark de comparadores declarados (solo maquetación; el modelo semántico no cambia)
        if not editorial_mod.STYLES.get(editorial, {}).get("photos"):
            raise _Exit(3, message="--benchmark requiere el estilo editorial candidate-c.")
        try:
            bench = benchmark_mod.load_config(benchmark_path, source_ids={s.get("id") for s in semantic.get("sources") or []})
            if benchmark_mod.has_errors(bench):
                raise _Exit(2, payload={"status": "invalid_benchmark", "stage": "M3 benchmark", "exit_code": 2,
                                        "findings": [dict(f, benchmark=r["id"]) for r in bench for f in r["findings"] if f["severity"] == "ERROR"]})
            layout_sem = benchmark_mod.augment(semantic, bench)
        except benchmark_mod.BenchmarkError as exc:
            raise _Exit(2, payload={"status": "invalid_benchmark", "stage": "M3 benchmark", "exit_code": 2,
                                    "findings": [{"code": exc.code, "severity": "ERROR", "message": exc.message}]})
    adaptive = bool(editorial_mod.STYLES.get(editorial, {}).get("adaptive"))
    if selection_bytes is not None and not adaptive:
        raise _Exit(3, message="--selection requiere el estilo editorial candidate-c-adaptive.")
    selection = coherence_report = None
    if adaptive:  # CER-MACRO-04 [EXPERIMENTAL]: selector de componentes (solo maquetación; el modelo semántico no cambia)
        try:
            overrides = selector.parse_overrides(json.loads(selection_bytes.decode("utf-8-sig")) if selection_bytes else None)
            decisions = selector.select(layout_sem, overrides, figure_fits=editorial_mod._figure_fits)
            layout_sem = selector.apply(layout_sem, decisions)
        except (selector.SelectionError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise _Exit(2, payload={"status": "invalid_selection", "stage": "CER-04 selector", "exit_code": 2,
                                    "findings": [{"code": "SEL-INVALID", "severity": "ERROR", "message": str(exc)}]})
        layout_sem = {**layout_sem, "layout_options": {k: overrides.get(k) for k in ("cover", "min_pt")}}
        selection, coherence_report = selector.summary(decisions), coherence_mod.check(semantic)
    if editorial != "classic":  # CER-MACRO-02: figuras inmaquetables → tabla (solo en la maquetación)
        layout_sem = editorial_mod.adapt_figures(layout_sem, editorial)
    if adaptive:  # decimales comunes por cifra y protección de límites, con independencia del modo de presentación
        layout_sem = selector.apply_precision(layout_sem, presentation)
    try:
        # ID-02 [EXPERIMENTAL]: selector editorial explícito; «classic» (predeterminado) es el motor anterior, sin cambios
        plan = (layout_plan.build_plan(semantic) if editorial == "classic"
                else editorial_mod.build_plan(layout_sem, editorial, photoset, getattr(presentation, "mode", "reader")))
    except layout_plan.LayoutError as exc:
        raise _Exit(2, payload={"status": "not_layoutable", "stage": "FUNC-05.1 layout_plan", "exit_code": 2,
                                "findings": [{"code": exc.code, "severity": "ERROR", "message": exc.message}],
                                **_engine_suggestion(semantic, editorial, getattr(presentation, "mode", "reader"))})
    if layout_plan.has_errors(plan):
        raise _Exit(2, payload={"status": "not_layoutable", "stage": "FUNC-05.1 layout_plan", "exit_code": 2,
                                "findings": plan["findings"],
                                **_engine_suggestion(semantic, editorial, getattr(presentation, "mode", "reader"))})
    try:
        html = layout_html.render_html(layout_sem, plan, presentation, resolved_identity,
                                       None if editorial == "classic" else editorial_mod.get_style(editorial), photoset)
    except layout_plan.LayoutError as exc:
        raise _Exit(2, payload={"status": "not_layoutable", "stage": "FUNC-05.1 layout_html", "exit_code": 2,
                                "findings": [{"code": exc.code, "severity": "ERROR", "message": exc.message}]})

    identity_summary = None
    if resolved_identity is not None:
        text = re.sub(r"<style>.*?</style>|<[^>]+>", " ", html, flags=re.S)
        resolved_identity.findings += identity_mod.check_glyphs({"fonts": resolved_identity.fonts}, text)
        identity_summary = resolved_identity.summary()
    scan = layout_html.scan_html(html)
    # CER-MACRO-02 [EXPERIMENTAL]: el texto visible debe conservar el modelo y la entrada antes de entregar nada
    differences = integrity_mod.conservation(layout_sem, plan, html, presentation, input_bytes)
    if adaptive:
        differences = differences + integrity_mod.selection(semantic, layout_sem)
    plan_json = layout_plan.plan_to_json(plan)
    pages = len(plan["pages"])
    limit = plan["constraints"]["page_limit"]
    results = [
        {"id": "BLD-COVERAGE", "result": "PASS" if not plan["unplaced"] else "FAIL",
         "detail": "todo bloque está colocado o absorbido" if not plan["unplaced"] else "hay bloques sin colocar"},
        {"id": "BLD-PAGE-LIMIT", "result": limit["status"],
         "detail": f"{pages} páginas; límite {limit['value']}" if limit["value"] is not None else "sin límite declarado"},
        {"id": "BLD-HTML-SELF-CONTAINED", "result": "PASS" if scan["self_contained"] else "FAIL",
         "detail": "sin scripts ni recursos externos" if scan["self_contained"] else str(scan)},
        {"id": "BLD-CONSERVATION", "result": "PASS" if not differences else "FAIL",
         "detail": ("el texto visible conserva cifras, signos, unidades, períodos, etiquetas, estados, advertencias y totales del modelo"
                    if not differences else f"{len(differences)} diferencia(s) entre el modelo y el HTML: el informe no es válido")},
        {"id": "BLD-NOT-APPROVED-BADGE", "result": "PASS" if scan["not_approved_badge"] else "FAIL",
         "detail": "la portada y los pies declaran «No aprobado»"},
        *([{"id": "BLD-EDITORIAL", "result": "PASS" if not any(f["severity"] == "ERROR" for f in plan["findings"]) else "FAIL",
            "detail": f"selector editorial «{editorial}» [EXPERIMENTAL, ID-02]: plan propio con {pages} páginas; la ocupación del plan es "
                      "una estimación (la medición real está en la inspección del PDF)"}] if editorial != "classic" else []),
        *([{"id": "BLD-IDENTITY", "result": "FAIL" if any(f["severity"] == "ERROR" for f in identity_summary["findings"]) else "PASS",
            "detail": ("perfil de identidad válido; " + (f"{sum(1 for f in identity_summary['findings'] if f['severity'] == 'WARNING')} advertencia(s)"
                                                         if any(f["severity"] == "WARNING" for f in identity_summary["findings"]) else "sin advertencias")
                       + "; la identidad solo cambia la apariencia (el modelo semántico no la recibe)")},
           {"id": "BLD-IDENTITY-CONTRAST", "result": "PASS" if all(c["result"] == "PASS" for c in identity_summary["contrast_checks"]) else "FAIL",
            "detail": (f"{len(identity_summary['contrast_checks'])} pares comprobados con la razón de luminancia (medida de apoyo; "
                       "no es una declaración de conformidad de accesibilidad)")}] if identity_summary else []),
        *([{"id": "BLD-BENCHMARK", "result": "PASS",
            "detail": (f"benchmark de comparadores declarados [EXPERIMENTAL, M3]: {len(bench)} componente(s); estados "
                       f"{', '.join(sorted({r['status'] for r in bench}))}; valores declarados en la configuración, no verificados; "
                       "la selección automática definitiva no está implementada (SEM-08)")}] if bench is not None else []),
        *([{"id": "BLD-PHOTOS", "result": "FAIL" if photoset.has_errors() else "PASS",
            "detail": (f"capa fotográfica [EXPERIMENTAL, PH-01]: {len(photoset.placements)} colocación(es), uso «{photoset.usage}», "
                       f"{sum(1 for f in photoset.findings if f['severity'] == 'WARNING')} advertencia(s); origen/licencia declarados, "
                       "no verificados; la superficie es geométrica sobre la página completa; la medición con navegador es aparte")}]
          if photoset is not None else []),
        *([{"id": "BLD-SELECTION", "result": "PASS" if not any(d["code"] == "INT-SELECTION" for d in differences) else "FAIL",
            "detail": (f"selector de componentes [EXPERIMENTAL]: {selection['components']}; {selection['provisional']} recomendación(es) "
                       f"provisional(es) y {selection['overrides']} elección(es) del usuario; toda cifra del modelo sigue presente")},
           {"id": "BLD-COHERENCE", "result": "PASS" if coherence_report["status"] == "OK" else "WARN",
            "detail": (f"{len(coherence_report['findings'])} aviso(s) de coherencia del encargo; no se modifica el contenido; "
                       "no evalúa audiencia ni veracidad")}] if adaptive else []),
        {"id": "BLD-OVERFLOW-MEASURED", "result": "NOT_TESTED",
         "detail": "solo se evalúa el presupuesto estático; la medición con navegador es de FUNC-05.2"},
        {"id": "BLD-PDF", "result": "NOT_TESTED", "detail": "FUNC-05.2: el PDF no se genera en este bloque"},
        {"id": "BLD-A4-TOLERANCE", "result": "NOT_TESTED",
         "detail": "tolerancia A4 de 1 pt provisional; se evalúa con el PDF"},
    ]
    return {
        "presentation": presentation.summary(), "date_checks": date_checks, "identity": identity_summary,
        "selection": selection, "coherence": coherence_report,
        "editorial": editorial, "photos": photoset.summary() if photoset is not None else None,
        "benchmark": benchmark_mod.summary(bench) if bench is not None else None,
        "semantic_sha256": _sha256(json.dumps(semantic, ensure_ascii=False, sort_keys=True).encode("utf-8")),
        "advisories": chart_advisories(layout_sem, plan),
        "differences": differences, "layout_semantic": layout_sem, "semantic": semantic, "plan": plan, "html": html, "plan_json": plan_json, "results": results,
        "stages": {
            "validator": {"delivery_readiness": {k: (validation.get("delivery_readiness") or {}).get(k)
                                                 for k in ("state", "approved", "blocking_codes")},
                          "warnings": (validation.get("structure") or {}).get("warnings")},
            "ledger": {"status": ledger.get("status"),
                       "by_traceability_status": (ledger.get("summary") or {}).get("by_traceability_status"),
                       "by_calculation_status": (ledger.get("summary") or {}).get("by_calculation_status")},
            "composer": {"status": semantic.get("status"),
                         "pending_actions": len(semantic.get("pending_actions") or []),
                         "findings": len(semantic.get("findings") or [])},
        },
        "strict_flag": bool(
            (validation.get("structure") or {}).get("warnings")
            or semantic.get("pending_actions")
            or any(f.get("severity") == "WARNING" for f in plan["findings"])
            or date_checks["status"] == "WARNINGS"
            or bool(identity_summary and any(f["severity"] == "WARNING" for f in identity_summary["findings"]))
            or bool(photoset is not None and any(f["severity"] == "WARNING" for f in photoset.findings))
            or bool(bench is not None and any(f["severity"] == "WARNING" for r in bench for f in r["findings"]))
            or bool(coherence_report and coherence_report["status"] != "OK")
        ),
    }


def _build_report(art: dict, input_bytes: bytes, directives_bytes: bytes | None,
                  presentation_bytes: bytes | None = None, identity_bytes: bytes | None = None,
                  photos_bytes: bytes | None = None, benchmark_bytes: bytes | None = None,
                  selection_bytes: bytes | None = None) -> dict:
    plan = art["plan"]
    editorial_info = {} if art["editorial"] == "classic" else {"editorial": {
        "style": art["editorial"], "version": editorial_mod.EDITORIAL_VERSION, "status": editorial_mod.STATUS,
        "archetypes": plan["editorial"]["archetypes"], "estimated_fill": plan["editorial"]["fill"]}}
    return {
        "builder": BUILDER,
        "status": "integrity_failed" if art["differences"] else "html_generated",
        "approved": False,
        "note": "El código de salida 0 significa HTML generado, no informe aprobado.",
        "inputs": {"input_sha256": _sha256(input_bytes),
                   "directives_sha256": _sha256(directives_bytes) if directives_bytes is not None else None,
                   "presentation_sha256": _sha256(presentation_bytes) if presentation_bytes is not None else None,
                   **({"identity_sha256": _sha256(identity_bytes)} if identity_bytes is not None else {}),
                   **({"photos_sha256": _sha256(photos_bytes)} if photos_bytes is not None else {}),
                   **({"benchmark_sha256": _sha256(benchmark_bytes)} if benchmark_bytes is not None else {}),
                   **({"selection_sha256": _sha256(selection_bytes)} if selection_bytes is not None else {})},
        "presentation": art["presentation"],
        **({"identity": art["identity"]} if art["identity"] is not None else {}),
        **editorial_info,
        **({"photos": art["photos"]} if art.get("photos") is not None else {}),
        **({"benchmark": art["benchmark"]} if art.get("benchmark") is not None else {}),
        **({"selection": art["selection"], "coherence": art["coherence"]} if art.get("selection") is not None else {}),
        "semantic_sha256": art["semantic_sha256"],
        "date_checks": art["date_checks"],
        "stages": art["stages"],
        "layout": {
            "pages": len(plan["pages"]),
            "density": plan["density"],
            "page_size": plan["page_size"],
            "figures": len(plan["figures"]),
            "absorbed_blocks": len(plan["absorbed"]),
            "unplaced_blocks": len(plan["unplaced"]),
            "findings": plan["findings"],
        },
        "outputs": {
            "layout-plan.json": {"sha256": _sha256(art["plan_json"].encode("utf-8"))},
            "report.html": {"sha256": _sha256(art["html"].encode("utf-8"))},
        },
        "results": art["results"],
        **({"integrity_findings": art["differences"]} if art["differences"] else {}),
        **({"advisories": art["advisories"]} if art["advisories"] else {}),
        "limitations": [
            "Solo datos sintéticos; documentos reales NOT TESTED.",
            "El presupuesto de página es estático y provisional; el desbordamiento no se mide aquí.",
            "Tipografía por nombre de familia (Noto Sans/Noto Serif, respaldo DejaVu); no se incrustan fuentes.",
            "Verificado solo con Python 3.12.3 en Windows 11; otras plataformas NOT TESTED.",
        ],
    }


def _prepare_out(path: str, overwrite: bool) -> None:
    if os.path.exists(path) and not os.path.isdir(path):
        raise _Exit(3, message="`--out` existe y no es un directorio.")
    if os.path.isdir(path) and os.listdir(path):
        if not overwrite:
            raise _Exit(3, message="`--out` no está vacío: use un directorio nuevo o `--overwrite`.")
        unexpected = [n for n in os.listdir(path) if n not in OUTPUT_NAMES]
        if unexpected:
            raise _Exit(3, message="`--out` contiene archivos ajenos: no se sobrescribe ni se borra nada.")


def _write(path: str, name: str, text: str) -> None:
    with open(os.path.join(path, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main(argv=None) -> int:
    parser = _Parser(description="Construye un informe HTML multipágina (FUNC-05.1 · FUNC-05.6, preliminar).")
    parser.add_argument("file", help="Entrada report-input v0.1 (JSON), o «-» para la entrada estándar.")
    parser.add_argument("--directives", metavar="ARCHIVO", help="Directivas del agente (JSON) para FUNC-04.")
    parser.add_argument("--presentation", metavar="ARCHIVO",
                        help="Presentación (JSON, FUNC-05.6): modo lector/auditoría, decimales por unidad o métrica, "
                             "fecha de emisión, versión y texto de pie. No modifica los datos ni el contrato.")
    parser.add_argument("--identity", metavar="ARCHIVO",
                        help="Perfil de identidad corporativa (JSON, ID-01): colores, logotipo local opcional, tipografía y "
                             "tratamiento de marca. Solo cambia la apariencia; sin él, el comportamiento es el predeterminado.")
    parser.add_argument("--editorial", choices=("classic",) + tuple(editorial_mod.STYLES), default="classic",
                        help="Selector editorial (ID-02, EXPERIMENTAL): «classic» (predeterminado) es el motor anterior; "
                             "«candidate-a», «candidate-b», «candidate-c» y «candidate-c-adaptive» son direcciones ensayables sobre el mismo modelo.")
    parser.add_argument("--photos", metavar="ARCHIVO",
                        help="Configuración fotográfica (JSON `photo-config` v0.1, PH-01 EXPERIMENTAL; solo con --editorial candidate-c). "
                             "Independiente de report-input; sin él no hay fotografías. Prueba privada: no publicar ni distribuir.")
    parser.add_argument("--benchmark", metavar="ARCHIVO",
                        help="Benchmark de comparadores declarados (JSON `benchmark-config` v0.1, M3 EXPERIMENTAL; solo con --editorial candidate-c). "
                             "Independiente de report-input; valores declarados, no verificados.")
    parser.add_argument("--selection", metavar="ARCHIVO",
                        help="Elecciones del usuario sobre componentes (JSON `selection` v0.1, CER-MACRO-04 EXPERIMENTAL; solo con "
                             "--editorial candidate-c-adaptive): tarjetas pedidas, componente por bloque, portada y piso de 8 pt.")
    parser.add_argument("--out", required=True, metavar="DIR", help="Directorio de salida (nuevo o vacío).")
    parser.add_argument("--overwrite", action="store_true",
                        help="Permite reescribir solo los tres archivos de salida de una construcción previa.")
    parser.add_argument("--strict", action="store_true",
                        help="Devuelve 1 si hay advertencias o acciones pendientes (la salida se escribe igual).")
    args = parser.parse_args(argv)
    try:
        if args.file == "-":
            input_bytes = sys.stdin.buffer.read(MAX_INPUT_BYTES + 1)
        else:
            if not os.path.isfile(args.file):
                raise _Exit(3, message="No se puede leer: la ruta no es un archivo.")
            with open(args.file, "rb") as fh:
                input_bytes = fh.read(MAX_INPUT_BYTES + 1)
        if len(input_bytes) > MAX_INPUT_BYTES:
            raise _Exit(2, payload={"status": "invalid_input", "stage": "lectura", "exit_code": 2,
                                    "findings": [{"code": "BLD-INPUT-TOO-LARGE", "severity": "ERROR",
                                                  "message": "La entrada supera 1 MiB."}]})
        directives_bytes = None
        if args.directives:
            if not os.path.isfile(args.directives):
                raise _Exit(3, message="No se puede leer un archivo indicado.")
            with open(args.directives, "rb") as fh:
                directives_bytes = fh.read(MAX_INPUT_BYTES + 1)
        presentation_bytes = None
        if args.presentation:
            if not os.path.isfile(args.presentation):
                raise _Exit(3, message="No se puede leer un archivo indicado.")
            with open(args.presentation, "rb") as fh:
                presentation_bytes = fh.read(MAX_INPUT_BYTES + 1)
        identity_bytes = None
        if args.identity:
            if not os.path.isfile(args.identity):
                raise _Exit(3, message="No se puede leer un archivo indicado.")
            with open(args.identity, "rb") as fh:
                identity_bytes = fh.read(identity_mod.MAX_PROFILE_BYTES + 1)
        photos_bytes = None
        if args.photos:
            if not os.path.isfile(args.photos):
                raise _Exit(3, message="No se puede leer un archivo indicado.")
            with open(args.photos, "rb") as fh:
                photos_bytes = fh.read(MAX_INPUT_BYTES + 1)
        benchmark_bytes = None
        if args.benchmark:
            if not os.path.isfile(args.benchmark):
                raise _Exit(3, message="No se puede leer un archivo indicado.")
            with open(args.benchmark, "rb") as fh:
                benchmark_bytes = fh.read(MAX_INPUT_BYTES + 1)
        selection_bytes = None
        if args.selection:
            if not os.path.isfile(args.selection):
                raise _Exit(3, message="No se puede leer un archivo indicado.")
            with open(args.selection, "rb") as fh:
                selection_bytes = fh.read(MAX_INPUT_BYTES + 1)
        _prepare_out(args.out, args.overwrite)
        art = build(input_bytes, directives_bytes, os.path.abspath(args.directives) if args.directives else None,
                    presentation_bytes, os.path.abspath(args.identity) if args.identity else None, args.editorial,
                    os.path.abspath(args.photos) if args.photos else None, os.path.abspath(args.benchmark) if args.benchmark else None,
                    selection_bytes)
        report = _build_report(art, input_bytes, directives_bytes, presentation_bytes, identity_bytes, photos_bytes, benchmark_bytes,
                               selection_bytes)
        report_text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        os.makedirs(args.out, exist_ok=True)
        _write(args.out, "layout-plan.json", art["plan_json"])
        _write(args.out, "report.html", art["html"])
        _write(args.out, "build-report.json", report_text)
        sys.stdout.write(report_text)
        if art["differences"]:  # los archivos se conservan como evidencia; pdf_build se negará a imprimirlos
            sys.stderr.write("Integridad: el HTML no conserva el modelo; el informe NO es válido (ver integrity_findings).\n")
            return 1
        return 1 if (args.strict and art["strict_flag"]) else 0
    except _Exit as exc:
        if exc.payload is not None:
            sys.stdout.write(json.dumps(exc.payload, ensure_ascii=False, indent=2) + "\n")
        if exc.message:
            sys.stderr.write(exc.message + "\n")
        return exc.code
    except OSError:
        sys.stderr.write("Error de lectura o escritura.\n")
        return 3
    except Exception:  # defecto interno: sin trazas ni datos de entrada
        sys.stderr.write("Error interno de report_build: es un defecto.\n")
        return 4


if __name__ == "__main__":
    sys.exit(main())
