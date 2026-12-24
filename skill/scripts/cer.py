#!/usr/bin/env python3
"""Punto de entrada de la Skill (candidato experimental). Solo biblioteca estándar; sin red; no cambia configuración global.
Subcomandos: diagnose · inspect · propose · catalog · facts · report · verify · preview · validate · selftest."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True      # no deja `__pycache__` dentro de la Skill instalada
import tempfile

for _stream in (sys.stdout, sys.stderr):       # con la salida canalizada Windows usaría cp1252 y se perderían las tildes
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
ENGINE = os.path.join(PKG, "engine")
TOOLS = os.path.join(ENGINE, "tools")
PY = [sys.executable, "-I", "-B", "-X", "utf8"]
PASSTHROUGH = {"facts": "question_report.py", "report": "question_report.py", "verify": "question_report.py",
               "validate": "validate_input.py"}      # sin la ruta clásica `build`: aceptaba texto libre declarado como dato


def run(script, args, **kw):
    # las rutas de la persona se resuelven contra su directorio actual
    return subprocess.run(PY + [os.path.join(TOOLS, script)] + args, **kw)


def engine():
    sys.path.insert(0, TOOLS)
    import inputs
    import question_report
    import request_brief
    import txt_intake
    return inputs, question_report, request_brief, txt_intake


def read(paths):
    out = []
    for path in paths:
        with open(path, "rb") as fh:
            out.append((os.path.basename(path), fh.read(1024 * 1024 + 1)))
    return out


def show(value):
    print(json.dumps(value, ensure_ascii=False, indent=1, default=str))


def inspect(args) -> int:
    inputs, _qr, _brief, txt_intake = engine()
    try:
        files = [inputs.as_text(name, raw) for name, raw in read(args.data)]
    except inputs.InputError as exc:
        show({"status": "invalid", "message": str(exc)})
        return 2
    import statements
    statement = statements.convert(files)
    if statement:
        files = statement["files"]
    intake = txt_intake.parse(files)
    if statement:
        intake["findings"] = intake["findings"] + statement["findings"]
        intake["ok"] = intake["ok"] and statement["ok"]
    table = {}
    series = intake.get("series_periods") or []
    for o in txt_intake.all_observations(intake):
        entry = table.setdefault(o["indicator"], {"unidades": [], "entidades": [], "periodos": [], "mejor": []})
        for key, value in (("unidades", o["unit"]), ("entidades", o["entity"]), ("periodos", o["period"][2]),
                           ("mejor", o["polarity"])):
            if value and value not in entry[key]:
                entry[key].append(value)
    show({**({"estados_financieros": statement["summary"],
              "avisos_de_lectura": [f["message"] for f in statement["findings"]]} if statement else {}),
          "periodos": [p[2] for p in intake["periods"]],
          **({"serie": [p[2] for p in series]} if series else {}),
          "tipo_de_comparacion": "entre entidades y períodos" if intake["benchmark"] == "competitive" else "entre períodos",
          "entidades": [e for e in intake["entities"] if e != txt_intake.OWN], "entidad_foco": intake["focus"],
          "indicadores": table, "composiciones_declaradas": intake.get("compositions"),
          "problemas": [f["message"] for f in intake["findings"] if f["severity"] != "INFO"],
          "se_puede_construir": intake["ok"]})
    return 0 if intake["ok"] else 1


def propose(args) -> int:
    _inputs, qr, request_brief, _txt = engine()
    brief = request_brief.from_object({"content_pages": args.pages, **({"organization": args.organization}
                                                                       if args.organization else {})})
    result = qr.build(brief, read(args.data), draft=True, measure=None)
    show({"preguntas_propuestas": [{"pregunta": p["question"], "indicadores": p["indicators"], "composicion": p["layout"],
                                    "titular": p["headline"]} for p in result.get("pages") or []],
          "no_caben": result.get("unused_questions"), "faltan_datos_para": result.get("missing_for_pages"),
          "preguntar": [q for q in result["questions_for_user"] if "maquetación" not in q]})
    return 0 if result.get("pages") else 1


def preview(out: str) -> int:
    """Una imagen PNG por página de `out/report.html`, para revisarlas sin lector de PDF."""
    engine()
    import geometry
    import pdf_build
    edge = pdf_build.find_edge()
    if edge is None:
        print("BLOCKED: no hay navegador local; revise el PDF o el HTML a mano.")
        return 1
    with open(os.path.join(out, "report.html"), encoding="utf-8") as fh:
        doc = fh.read()
    head = doc[:doc.index("</head>")] + "<style>body{background:#fff}.page{margin:0}</style></head><body>"
    pages = re.findall(r'<section class="page.*?</section>', doc, re.S)
    width, height = (geometry.from_document(doc) or geometry.A4_LANDSCAPE).size_px      # la ventana mide una página
    target = os.path.abspath(os.path.join(out, "preview"))
    os.makedirs(target, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="cer-preview-")
    try:
        for i, page in enumerate(pages, 1):
            source = os.path.join(tmp, "page.html")
            with open(source, "w", encoding="utf-8") as fh:
                fh.write(head + page + "</body></html>")
            image = os.path.join(target, f"p{i:02d}.png")
            if os.path.isfile(image):
                os.remove(image)
            subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                            f"--window-size={width},{height}",
                            f"--user-data-dir={os.path.join(tmp, 'profile')}", f"--screenshot={image}",
                            pathlib.Path(source).as_uri()], capture_output=True, timeout=90, check=False,
                           env=pdf_build.browser_env())
            # el lanzador puede terminar antes de que la imagen esté escrita
            if not pdf_build.wait_for_file(image, b"IEND", 60):
                print(f"BLOCKED: el navegador no generó la imagen de la página {i}.")
                return 1
    finally:        # un perfil que el navegador aún retiene no convierte la vista previa en un error
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(pages)} imágenes en {target}: ábralas y revise cada página.")
    return 0


def check_manifest():
    path = os.path.join(PKG, "MANIFEST.sha256")
    if not os.path.isfile(path):
        return "NOT TESTED", "no hay MANIFEST.sha256 (copia de desarrollo)"
    bad, listed = [], set()
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            digest, rel = line.rstrip("\n").split("  ", 1)
            listed.add(rel)
            target = os.path.join(PKG, rel)
            if not os.path.isfile(target):
                bad.append(rel + " (falta)")
                continue
            with open(target, "rb") as fh2:
                if hashlib.sha256(fh2.read()).hexdigest() != digest:
                    bad.append(rel + " (alterado)")
    for folder in (TOOLS, HERE):   # código añadido junto al motor también invalida el paquete
        for name in sorted(os.listdir(folder)):
            rel = os.path.relpath(os.path.join(folder, name), PKG).replace("\\", "/")
            if name.endswith((".py", ".pyc", ".pyd", ".dll")) and rel not in listed:
                bad.append(rel + " (no figura en el manifiesto)")
    return ("PASS", f"{len(listed)} archivos íntegros") if not bad else ("FAIL", "; ".join(bad[:5]))


def measurement_paths(edge) -> list:
    """Cada vía de medición contra un documento de resultado conocido (IA-17): un navegador presente no garantiza que mida."""
    blocked = "BLOCKED"
    if not edge:
        return [(blocked, "Medición", "sin navegador: cabida, gráficos en página e impresión sin comprobar")]
    import layout_probe
    import pdf_build
    import pdf_inspect
    doc = ('<!DOCTYPE html><html><head><title>patron</title><style>@page{size:100mm 60mm;margin:0}body{margin:0}'
           'section.page{width:100mm;height:60mm;font:10pt sans-serif}p{margin:0}</style></head><body><section class="page">'
           '<p>PATRON</p></section></body></html>')
    detail = layout_probe.measure_detail(doc, timeout=45)
    model = detail["model"]
    found = bool(model) and len(model) == 1 and any(e["text"] == "PATRON" for e in model[0]["els"])
    how = {"dump-dom": "vía salida de --dump-dom", "pdf": "vía PDF temporal de respaldo, porque " + detail["reason"]}
    out = [("PASS" if found else blocked, "Medición (DOM)", f"el patrón se mide ({how[detail['via']]})" if found else
            "NOT TESTED: no se midió por ninguna vía (" + (detail["reason"] or "el modelo no trae el patrón") + "); cabida, "
            "contraste, solapamientos, tipografía y visibilidad de gráficos quedarán sin probar")]
    if os.environ.get(pdf_build.COMPAT_VARIABLE):
        out.append(("N/A", "Compatibilidad", f"{pdf_build.COMPAT_VARIABLE} está definida: el motor la retira solo para el "
                    "navegador que abre; el entorno no se cambia"))
    tmp = tempfile.mkdtemp(prefix="cer-diag-")
    try:
        source, target = os.path.join(tmp, "patrón #1.html"), os.path.join(tmp, "patrón.pdf")
        with open(source, "w", encoding="utf-8") as fh:
            fh.write(doc)
        try:
            pdf_build.print_to_pdf(edge, source, target, timeout=45)
            with open(target, "rb") as fh:
                printed = pdf_inspect.inspect_pdf(fh.read())["page_count"] == 1
        except Exception:           # cualquier fallo de impresión se informa como control bloqueado, no como error
            printed = False
        out.append(("PASS" if printed else blocked, "Impresión PDF", "el patrón se imprime" if printed else
                    "el navegador no produjo el PDF del patrón"))
        image = os.path.join(tmp, "patrón.png")
        try:
            subprocess.run([edge, "--headless=new", "--disable-gpu", "--no-first-run", "--window-size=378,227",
                            f"--user-data-dir={os.path.join(tmp, 'captura')}", f"--screenshot={image}",
                            pathlib.Path(source).as_uri()], capture_output=True, timeout=45, check=False,
                           env=pdf_build.browser_env())
        except (OSError, subprocess.TimeoutExpired):
            pass
        shot = pdf_build.wait_for_file(image, b"IEND", 15)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out.append(("PASS" if shot else blocked, "Captura", "el patrón se dibuja" if shot else
                "el navegador no produjo la imagen: vista previa y contraste sobre fotografía quedarán sin probar"))
    return out


def diagnose() -> int:
    results = []
    v = sys.version_info
    results.append(("PASS" if (v.major, v.minor) >= (3, 12) else "FAIL", "Python",
                    f"{v.major}.{v.minor}.{v.micro} (probado con 3.12.3 y 3.14.3)"))
    results.append(("PASS" if sys.platform == "win32" else "NOT TESTED", "Plataforma", sys.platform))
    status, detail = check_manifest()
    results.append((status, "Manifiesto", detail))
    try:
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "w"), "w") as fh:
                fh.write("ok")
        results.append(("PASS", "Escritura temporal", "disponible"))
    except OSError:
        results.append(("FAIL", "Escritura temporal", "no disponible"))
    engine()
    import pdf_build
    edge = pdf_build.find_edge()
    results.append(("PASS" if edge else "BLOCKED", "Microsoft Edge",
                    edge or "sin navegador: HTML sí; sin PDF ni medición de cabida"))
    results += measurement_paths(edge)
    try:
        import PIL  # noqa: F401
        results.append(("PASS", "Pillow (opcional)", "las fotografías se reducen y recortan"))
    except ImportError:
        results.append(("N/A", "Pillow (opcional)", "ausente: las fotografías se incrustan sin reducir"))
    for status, name, detail in results:
        print(f"{status:<11}{name:<20}{detail}")
    return 2 if any(r[0] == "FAIL" for r in results) else 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in PASSTHROUGH:
        extra = ["--verify"] if argv[0] == "verify" else ["--facts"] if argv[0] == "facts" else []
        # Lenguaje gráfico de la Skill: premium, salvo que la solicitud, el plan o la orden elijan otro.
        style = ["--default-chart-style", "premium"] if PASSTHROUGH[argv[0]] == "question_report.py" else []
        return run(PASSTHROUGH[argv[0]], style + argv[1:] + extra).returncode
    parser = argparse.ArgumentParser(prog="cer.py", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("diagnose", "selftest"):
        sub.add_parser(name)
    for name in ("inspect", "propose"):
        p = sub.add_parser(name)
        p.add_argument("--data", nargs="+", required=True)
        if name == "propose":
            p.add_argument("--organization")
            p.add_argument("--pages", type=int, default=16)
    p = sub.add_parser("preview")
    p.add_argument("out", help="carpeta de salida de `report`")
    p = sub.add_parser("catalog")
    p.add_argument("folder")
    p.add_argument("--out", required=True)
    for name in PASSTHROUGH:
        sub.add_parser(name, help=f"ver: python engine/tools/{PASSTHROUGH[name]} --help")
    args = parser.parse_args(argv)
    if args.command == "diagnose":
        return diagnose()
    if args.command == "selftest":
        if not os.path.isdir(os.path.join(ENGINE, "tests")):
            print("NOT TESTED  Autoprueba: esta distribución no incluye las pruebas; use la distribución de validación "
                  "(la que trae ejemplos).")
            return 1
        return subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-X", "dev", "-W", "error", "-m", "unittest",
                               "discover", "-s", "tests"], cwd=ENGINE).returncode
    if args.command == "preview":
        return preview(args.out)
    if args.command == "catalog":
        return run("photo_library.py", ["scan", args.folder, "--out", args.out]).returncode
    try:
        return inspect(args) if args.command == "inspect" else propose(args)
    except OSError:
        print("No se pudo leer un archivo.", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
