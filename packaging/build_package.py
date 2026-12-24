#!/usr/bin/env python3
"""Arma el paquete de la Skill desde `skill/` (instrucciones y ejemplos) y `tools/` + `tests/` (única fuente del motor).

No hay copias del motor que mantener a mano: el paquete se genera y lleva `MANIFEST.sha256`. Sin fotografías, sin
catálogos, sin documentos de referencia ni binarios, y sin el informe vertical antiguo (`report_build.py`), que no aplica
el control semántico. Con `--sin-ejemplos` (sesión limpia) no viajan ejemplos ni pruebas, que contienen planes y
respuestas esperadas.

Uso: python -I -B -X utf8 packaging/build_package.py --out CARPETA [--sin-ejemplos] [--zip]
"""
import argparse
import hashlib
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "skill"
NAME = "corporate-editorial-reports"
TESTS = ("test_question_report.py", "test_inputs.py", "test_planned.py", "test_claims.py", "test_semantic_gate.py",
         "test_art_direction.py", "test_quality.py", "test_charts_pro.py", "test_intelligence.py",
         "test_photo_intelligence.py", "test_stats_core.py", "test_series.py", "test_approval.py",
         "test_robustness.py", "test_chart_fidelity.py", "test_photo_reporting.py")
LEFT_OUT = ("report_build.py",)
# Lista positiva de lo que puede viajar. Un archivo nuevo en `skill/` o `tools/` detiene el armado hasta declararlo aquí.
SKILL_FILES = (
    "CHANGELOG.md", "NOTICE.md", "README.md", "SKILL.md", "examples/benchmark/cuadro-2025.txt",
    "examples/benchmark/cuadro-2026.txt", "examples/benchmark/plan.json", "examples/benchmark/solicitud.txt",
    "examples/estado-financiero/inspeccion-2025.txt", "examples/estado-financiero/inspeccion-2026.txt",
    "examples/estado-financiero/plan.json", "examples/estado-financiero/solicitud.txt",
    "examples/serie-trimestral/datos.txt", "examples/serie-trimestral/plan.json",
    "examples/serie-trimestral/solicitud.txt", "install.py", "references/BRIEF.md", "references/COMPATIBILITY.md",
    "references/DATA-FORMATS.md", "references/EDITORIAL.md", "references/INSTALL.md", "references/LIMITATIONS.md",
    "references/PHOTOS-IDENTITY.md", "references/PLAN.md", "references/PRIVACY.md", "references/QUICKSTART.md",
    "references/STATEMENTS.md", "references/STATISTICS.md", "references/TROUBLESHOOTING.md", "scripts/cer.py",
)
ENGINE_TOOLS = (
    "art_direction.py", "benchmark.py", "chart_check.py", "charts.py", "charts_pro.py", "charts_series.py",
    "claims.py", "claims_check.py", "claims_stats.py", "coherence.py", "compose.py", "date_check.py",
    "editorial.py", "editorial_composer.py", "evidence_ledger.py", "evidence_map.py", "facts.py", "findings.py",
    "identity.py", "inputs.py", "integrity.py", "layout_html.py", "layout_plan.py", "layout_probe.py",
    "narrative.py", "number_format.py", "number_policy.py", "pageplan.py", "pdf_build.py", "pdf_inspect.py",
    "photo.py", "photo_contrast.py", "photo_library.py", "planned.py", "premium.py", "quality.py",
    "quality_diff.py", "question_report.py", "request_brief.py", "review.py", "selector.py", "series.py",
    "statements.py", "stats_core.py", "style.py", "txt_intake.py", "validate_input.py", "variants.py",
)
FIXED_DATE = (1980, 1, 1, 0, 0, 0)         # metadatos fijos: el mismo contenido da el mismo ZIP
FORBIDDEN_SUFFIXES = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf", ".zip", ".pyc", ".ttf", ".otf", ".woff", ".woff2")
PRIVATE = re.compile(r"[A-Z]:\\+Users\\+|/Users/[a-z]|@gmail\.|@outlook\.|@hotmail\.|-----BEGIN [A-Z ]*PRIVATE KEY|"
                     r"\bghp_[A-Za-z0-9]{20,}|\bsk-[A-Za-z0-9_-]{20,}")


def undeclared() -> list:
    """Archivos de las carpetas de origen que no figuran en la lista positiva, y declarados que faltan."""
    found = [p.relative_to(SOURCE).as_posix() for p in SOURCE.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    tools = [p.name for p in (ROOT / "tools").glob("*.py") if p.name not in LEFT_OUT]
    return sorted([f"skill/{n}" for n in set(found) ^ set(SKILL_FILES)] + [f"tools/{n}" for n in set(tools) ^ set(ENGINE_TOOLS)])


def write_zip(folder: Path, target: Path) -> str:
    """ZIP con orden, fechas y permisos fijos. Misma entrada, mismo Python y zlib: mismos bytes."""
    with zipfile.ZipFile(target, "w") as archive:
        for p in sorted((p for p in folder.rglob("*") if p.is_file()), key=lambda p: p.relative_to(folder.parent).as_posix()):
            info = zipfile.ZipInfo(p.relative_to(folder.parent).as_posix(), date_time=FIXED_DATE)
            info.create_system, info.external_attr = 3, 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, p.read_bytes(), compresslevel=9)
    return hashlib.sha256(target.read_bytes()).hexdigest()


def edit(path: Path, pairs) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old not in text:
            raise SystemExit(f"{path.name}: no está el texto que la variante sin ejemplos debía quitar: {old!r}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8", newline="\n")


def build(out: Path, sin_ejemplos: bool = False) -> list:
    dist = out / NAME
    unknown = undeclared()
    if unknown:
        raise SystemExit(f"paquete rechazado: archivos sin declarar en la lista positiva: {unknown}")
    if dist.exists():
        if any(dist.iterdir()) and not (dist / "MANIFEST.sha256").is_file():
            raise SystemExit(f"{dist} existe y no es un paquete anterior: no se borra.")
        shutil.rmtree(dist)
    for name in SKILL_FILES:
        if not (sin_ejemplos and name.startswith("examples/")):
            (dist / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(SOURCE / name, dist / name)
    tools = sorted(p.name for p in (ROOT / "tools").glob("*.py") if p.name not in LEFT_OUT)
    for folder, source, names in (("engine/tools", "tools", tools), ("engine/tests", "tests", () if sin_ejemplos else TESTS)):
        for name in names:
            (dist / folder).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / source / name, dist / folder / name)
    if sin_ejemplos:
        edit(dist / "SKILL.md", [(" Ejemplo completo en `examples/`.", ""), ("python <skill>/scripts/cer.py selftest\n", "")])
        edit(dist / "references" / "INSTALL.md", [(" --selftest\n", "\n"), (" y, con `--selftest`, las pruebas del paquete", "")])
        edit(dist / "references" / "QUICKSTART.md", [(" --selftest\n", "\n"),
                                                     (" `--selftest` ejecuta las pruebas incluidas (varios minutos) y puede omitirse.", "")])
    files = sorted(p for p in dist.rglob("*") if p.is_file())
    blocked = [p.relative_to(dist).as_posix() for p in files if p.suffix.lower() in FORBIDDEN_SUFFIXES]
    private = []
    for p in files:
        body = p.read_bytes()
        if b"\x00" in body or b"data:image/" in body and p.suffix in (".html", ".json", ".md"):
            blocked.append(p.relative_to(dist).as_posix())
        found = PRIVATE.search(body.decode("utf-8", errors="replace"))
        if found:
            private.append(f"{p.relative_to(dist).as_posix()}: {found.group(0)[:30]}")
    if blocked or private:
        raise SystemExit(f"paquete rechazado. Binarios o recursos incrustados: {blocked}. Posibles datos privados: {private}")
    lines = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(dist).as_posix()}"
             for p in sorted(files, key=lambda p: p.relative_to(dist).as_posix())]
    (dist / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return lines


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True, help="carpeta donde crear el paquete (no dentro de skill/ ni tools/)")
    parser.add_argument("--sin-ejemplos", action="store_true")
    parser.add_argument("--zip", action="store_true", help="además, comprime el paquete")
    args = parser.parse_args(argv)
    out = Path(args.out).resolve()
    for inside in (SOURCE, ROOT / "tools", ROOT / "tests"):
        if out == inside or inside in out.parents:
            raise SystemExit("La salida no puede estar dentro de las carpetas de origen.")
    out.mkdir(parents=True, exist_ok=True)
    lines = build(out, args.sin_ejemplos)
    print(f"paquete: {len(lines)} archivos en {out / NAME}")
    if args.zip:
        target = out / f"{NAME}.zip"
        print(f"comprimido: {target.name} · SHA-256 {write_zip(out / NAME, target)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
