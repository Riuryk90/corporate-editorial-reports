#!/usr/bin/env python3
"""Verificación de integridad por separado, sin escribir nada y sin recorrer recursos privados (CER-RELEASE-CLOSURE-01).

1. DISTRIBUTION  contenido del ZIP o de la carpeta: CRC, rutas, manifiesto, huellas, lista positiva y patrones privados.
2. TECHNICAL     cada archivo del paquete coincide con su fuente en el repositorio (con --source).
3. FROZEN        artefactos congelados contra una lista `huella  ruta` entregada explícitamente (con --frozen).
4. PRIVATE       verificaciones sobre recursos excluidos: reservadas al propietario; aquí nunca se enumeran.

Un manifiesto que viaja con el paquete acredita integridad interna, no quién lo distribuyó: compare además la huella del ZIP
publicada por un canal aparte.

Uso: python -I -B -X utf8 packaging/verify_package.py PAQUETE [--source] [--frozen LISTA] [--sha256 HUELLA]
"""
import argparse
import hashlib
import pathlib
import sys
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import build_package as bp  # noqa: E402

EDITED_IN_CLEAN = ("SKILL.md", "references/INSTALL.md", "references/QUICKSTART.md")


def read_package(path: pathlib.Path):
    """({ruta relativa a la raíz del paquete: bytes}, [problemas de estructura])."""
    problems, files = [], {}
    if path.is_dir():
        for p in sorted(path.rglob("*")):
            if p.is_symlink():
                problems.append(f"enlace simbólico: {p.relative_to(path).as_posix()}")
            elif p.is_file() and "__pycache__" not in p.parts:
                files[p.relative_to(path).as_posix()] = p.read_bytes()
        return files, problems
    with zipfile.ZipFile(path) as archive:
        broken = archive.testzip()
        if broken:
            problems.append(f"CRC incorrecto: {broken}")
        names = [i.filename for i in archive.infolist()]
        if len({n.casefold() for n in names}) != len(names):
            problems.append("hay rutas repetidas")
        for name in names:
            parts = name.split("/")
            if name.startswith("/") or "\\" in name or ".." in parts or ":" in name or parts[0] != bp.NAME:
                problems.append(f"ruta no admitida: {name}")
                continue
            if not name.endswith("/"):
                files[name[len(bp.NAME) + 1:]] = archive.read(name)
    return files, problems


def allowed(name: str) -> bool:
    if name in bp.SKILL_FILES or name == "MANIFEST.sha256":
        return True
    if name.startswith("engine/tools/"):
        return name[len("engine/tools/"):] in bp.ENGINE_TOOLS
    return name.startswith("engine/tests/") and name[len("engine/tests/"):] in bp.TESTS


def distribution(files: dict, problems: list) -> list:
    out = list(problems)
    manifest = files.get("MANIFEST.sha256")
    if manifest is None:
        return out + ["falta MANIFEST.sha256"]
    listed = dict(line.split("  ", 1)[::-1] for line in manifest.decode("utf-8").splitlines() if line)
    actual = {n: hashlib.sha256(b).hexdigest() for n, b in files.items() if n != "MANIFEST.sha256"}
    out += [f"sin declarar en el manifiesto: {n}" for n in sorted(set(actual) - set(listed))]
    out += [f"declarado y ausente: {n}" for n in sorted(set(listed) - set(actual))]
    out += [f"huella distinta: {n}" for n in sorted(set(listed) & set(actual)) if listed[n] != actual[n]]
    out += [f"fuera de la lista positiva: {n}" for n in sorted(files) if not allowed(n)]
    for name, body in sorted(files.items()):
        if pathlib.PurePosixPath(name).suffix.lower() in bp.FORBIDDEN_SUFFIXES or b"\x00" in body:
            out.append(f"binario o recurso no admitido: {name}")
        if bp.PRIVATE.search(body.decode("utf-8", errors="replace")):
            out.append(f"posible dato privado: {name}")
    return out


def technical(files: dict) -> list:
    out = []
    examples = any(n.startswith("examples/") for n in files)
    for name, body in sorted(files.items()):
        if name == "MANIFEST.sha256" or (not examples and name in EDITED_IN_CLEAN):
            continue
        if name.startswith("engine/"):
            source = bp.ROOT / name[len("engine/"):]
        else:
            source = bp.SOURCE / name
        if not source.is_file() or source.read_bytes() != body:
            out.append(f"difiere de su fuente: {name}")
    return out


def frozen(listing: pathlib.Path) -> list:
    out = []
    for line in listing.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel = line.split("  ", 1)
        target = listing.parent / rel.strip()
        if not target.is_file():
            out.append(f"falta: {rel}")
        elif hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            out.append(f"alterado: {rel}")
    return out


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", help="ZIP o carpeta del paquete")
    parser.add_argument("--source", action="store_true", help="compara con las fuentes de este repositorio")
    parser.add_argument("--frozen", metavar="LISTA", help="archivo `huella  ruta` de artefactos congelados")
    parser.add_argument("--sha256", metavar="HUELLA", help="huella del ZIP publicada por un canal aparte")
    args = parser.parse_args(argv)
    path = pathlib.Path(args.package)
    files, problems = read_package(path)
    sections = [("DISTRIBUTION", distribution(files, problems), f"{len(files)} archivos")]
    if args.sha256:
        same = path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == args.sha256.lower()
        sections.append(("PUBLISHED-SHA256", [] if same else ["la huella del ZIP no es la publicada"], "coincide"))
    sections.append(("TECHNICAL", technical(files), "coincide con las fuentes") if args.source else ("TECHNICAL", None, ""))
    sections.append(("FROZEN", frozen(pathlib.Path(args.frozen)), "coincide con la lista") if args.frozen
                    else ("FROZEN", None, ""))
    for name, found, good in sections:
        if found is None:
            print(f"{'NOT TESTED':<11}{name:<18}no se pidió")
        else:
            print(f"{'FAIL' if found else 'PASS':<11}{name:<18}{'; '.join(found[:8]) if found else good}")
    print(f"{'NOT TESTED':<11}{'PRIVATE':<18}recursos excluidos: reservados al propietario, no se enumeran")
    return 2 if any(found for _n, found, _g in sections) else 0


if __name__ == "__main__":
    sys.exit(main())
