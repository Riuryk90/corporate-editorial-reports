#!/usr/bin/env python3
"""Verificación de un paquete antes de confiar en él (CER-RELEASE-CLOSURE-01; RA-09). No recorre recursos privados.

1. DISTRIBUTION      entradas regulares y rutas portables (antes de descomprimir nada), CRC, manifiesto, huellas,
                     lista positiva y patrones privados. Acredita INTEGRIDAD interna.
2. PUBLISHED-SHA256  la huella del ZIP obtenida por un canal aparte (--sha256). Sin ella un ZIP no se da por bueno.
3. TECHNICAL         el paquete está completo y cada archivo sale de su fuente en este repositorio (con --source).
                     Acredita PROCEDENCIA respecto de esta copia, no de quién la escribió.
4. FROZEN            artefactos congelados contra una lista `huella  ruta` entregada explícitamente (con --frozen).
5. PRIVATE           verificaciones sobre recursos excluidos: reservadas al propietario; aquí nunca se enumeran.

Nada de esto prueba AUTENTICIDAD: no hay firma digital. El manifiesto viaja con el paquete y la huella externa vale lo
que valgan el canal que la publicó y la confianza en quien distribuye.

Sin --extract no escribe nada. Con --extract CARPETA escribe el contenido en una carpeta nueva o vacía solo si todos los
controles pedidos pasan y la huella externa coincide.

Salida: 0 sin fallos; 1 falta la huella externa (no confiar ni extraer); 2 algún control falla.

Uso: python -I -B -X utf8 packaging/verify_package.py PAQUETE [--sha256 HUELLA] [--source] [--frozen LISTA]
     [--extract CARPETA]
"""
import argparse
import hashlib
import io
import os
import pathlib
import re
import stat
import sys
import unicodedata
import zipfile
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import build_package as bp  # noqa: E402

MANIFEST = "MANIFEST.sha256"
# Holgados frente al paquete real (unos 100 archivos y 2 MiB) y muy por debajo de lo que agotaría memoria o disco.
MAX_ENTRIES, MAX_ENTRY, MAX_TOTAL, MAX_ZIP, MAX_RATIO = 400, 4 << 20, 24 << 20, 32 << 20, 100
RESERVED = re.compile(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(COM|LPT)[0-9¹²³]", re.IGNORECASE)


def path_problem(name: str):
    """Por qué una ruta relativa con `/` no es segura o portable; None si lo es."""
    if not name:
        return "vacía"
    if any(unicodedata.category(c) in ("Cc", "Cf", "Cs") for c in name):
        return "carácter de control o invisible"
    if "\\" in name:
        return "barra invertida"
    if name.startswith("/"):
        return "ruta absoluta"
    if any(c in name for c in ':<>"|?*'):
        return "carácter no admitido en Windows (incluye unidad y flujos `:`)"
    for part in name.split("/"):
        if part in ("", ".", ".."):
            return "componente vacío o relativo"
        if part[-1] in ". ":
            return "punto o espacio al final"
        if RESERVED.fullmatch(part.split(".")[0].rstrip(" ")):
            return "nombre reservado de Windows"
    return None


def collisions(names) -> bool:
    """Dos rutas que un sistema de archivos sin distinción de mayúsculas o con NFC trataría como la misma."""
    keys = [unicodedata.normalize("NFC", unicodedata.normalize("NFC", n).casefold()) for n in names]
    return len(set(keys)) != len(keys)


def entry_problem(info: zipfile.ZipInfo):
    """Solo se admiten archivos regulares, sin cifrar, con compresión y tamaño razonables."""
    mode = info.external_attr >> 16
    if stat.S_IFMT(mode) not in (0, stat.S_IFREG):
        return "no es un archivo regular (enlace, directorio o especial)"
    if mode & 0o7000:
        return "permisos especiales"
    if info.orig_filename.endswith("/") or info.external_attr & 0x458:
        return "directorio, volumen, dispositivo o punto de reanálisis"
    if info.flag_bits & 0x41:
        return "entrada cifrada"
    if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        return "método de compresión no admitido"
    if info.extra or info.comment:
        return "campo extra o comentario no admitido"
    if info.file_size > MAX_ENTRY:
        return "tamaño desmesurado"
    if info.file_size > 65536 and info.file_size > MAX_RATIO * max(info.compress_size, 1):
        return "razón de compresión desmesurada"
    return None


def read_zip(data: bytes):
    """Primero se examina el índice; si algo no se admite, no se descomprime ninguna entrada."""
    files = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            problems = []
            if len(infos) > MAX_ENTRIES:
                return {}, ["demasiadas entradas"]
            if sum(i.file_size for i in infos) > MAX_TOTAL:
                return {}, ["tamaño total desmesurado"]
            if archive.comment or infos and min(i.header_offset for i in infos) != 0:
                problems.append("hay comentario o datos antepuestos al ZIP")
            names = [i.orig_filename for i in infos]      # `filename` ya trae `\` convertida y corta en el NUL
            if collisions(names):
                problems.append("hay rutas repetidas")
            for info, name in zip(infos, names):
                prefix, _, rel = name.partition("/")
                why = path_problem(name.rstrip("/")) or ("fuera de la carpeta del paquete" if prefix != bp.NAME or not rel
                                                         else None) or entry_problem(info)
                if why:
                    problems.append(f"ruta no admitida: {name!r} ({why})")
            if problems:
                return {}, problems
            for info in infos:
                files[info.orig_filename.partition("/")[2]] = archive.read(info)      # comprueba el CRC
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, RuntimeError, NotImplementedError, ValueError) as exc:
        return {}, [f"ZIP dañado o ilegible: {exc}"]
    return files, []


def read_folder(path: pathlib.Path):
    """Misma exigencia sobre una carpeta: ni enlaces, ni uniones, ni archivos especiales, ni bytecode sin declarar."""
    files, problems, total = {}, [], 0
    if path.is_symlink() or os.path.isjunction(path):
        return files, ["la carpeta del paquete es un enlace o una unión"]
    for folder, dirs, names in os.walk(path):
        for name in sorted(dirs + names):
            full = os.path.join(folder, name)
            rel = pathlib.Path(full).relative_to(path).as_posix()
            linked = os.path.islink(full) or os.path.isjunction(full)
            why = "enlace o unión" if linked else path_problem(rel)
            if name in dirs:
                if why:
                    problems.append(f"ruta no admitida: {rel!r} ({why})")
                    dirs.remove(name)
                continue
            if not why and not stat.S_ISREG(os.lstat(full).st_mode):
                why = "no es un archivo regular"
            size = 0 if why else os.path.getsize(full)
            total += size
            if not why and (size > MAX_ENTRY or total > MAX_TOTAL or len(files) >= MAX_ENTRIES):
                why = "tamaño o número de archivos desmesurado"
            if why:
                problems.append(f"ruta no admitida: {rel!r} ({why})")
            else:
                files[rel] = pathlib.Path(full).read_bytes()
    if collisions(files):
        problems.append("hay rutas repetidas")
    return files, problems


def read_package(path: pathlib.Path, data: bytes = None):
    """({ruta relativa a la raíz del paquete: bytes}, [problemas de estructura])."""
    if path.is_dir():
        return read_folder(path)
    if data is None:
        if not path.is_file():
            return {}, ["no existe el paquete"]
        if path.stat().st_size > MAX_ZIP:
            return {}, ["ZIP desmesurado"]
        data = path.read_bytes()
    return read_zip(data)


def allowed(name: str) -> bool:
    return name == MANIFEST or name in bp.contents()


def read_manifest(body: bytes):
    """({ruta: huella}, [problemas]). Formato exacto: `huella  ruta` y LF; sin repeticiones ni rutas peligrosas."""
    listed, problems = {}, []
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        return listed, ["manifiesto ilegible"]
    if not text.endswith("\n"):
        problems.append("manifiesto truncado")
    for line in text.split("\n")[:-1]:
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match or path_problem(match[2]) or match[2] == MANIFEST:
            problems.append(f"línea no válida en el manifiesto: {line[-40:]!r}")
        elif match[2] in listed:
            problems.append(f"repetida en el manifiesto: {match[2]}")
        else:
            listed[match[2]] = match[1]
    return listed, problems


def distribution(files: dict, problems: list) -> list:
    out = list(problems)
    if problems and not files:
        return out
    manifest = files.get(MANIFEST)
    if manifest is None:
        return out + ["falta MANIFEST.sha256"]
    listed, bad = read_manifest(manifest)
    out += bad
    actual = {n: hashlib.sha256(b).hexdigest() for n, b in files.items() if n != MANIFEST}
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
    """Completo y derivado de las fuentes: se compara con lo que el constructor escribiría (texto en LF)."""
    clean = not any(n.startswith("examples/") for n in files)
    expected = set(bp.contents(clean))
    out = [f"falta en el paquete: {n}" for n in sorted(expected - set(files))]
    for name, body in sorted(files.items()):
        if name == MANIFEST:
            continue
        try:
            same = name in expected and bp.payload(name, clean) == body
        except (OSError, ValueError):
            same = False
        if not same:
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


def extract(files: dict, dest: pathlib.Path) -> list:
    """Escribe lo ya verificado (desde memoria) en una carpeta nueva o vacía, sin sobrescribir nada."""
    if dest.is_symlink() or os.path.isjunction(dest):
        return ["el destino es un enlace o una unión"]
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        return ["el destino existe y no está vacío"]
    for name, body in sorted(files.items()):
        target = dest / bp.NAME / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "xb") as fh:
            fh.write(body)
    return []


def line(status: str, name: str, text: str) -> None:
    print(f"{status:<11}{name:<18}{text}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", help="ZIP o carpeta del paquete")
    parser.add_argument("--source", action="store_true", help="compara con las fuentes de este repositorio")
    parser.add_argument("--frozen", metavar="LISTA", help="archivo `huella  ruta` de artefactos congelados")
    parser.add_argument("--sha256", metavar="HUELLA", help="huella del ZIP publicada por un canal aparte")
    parser.add_argument("--extract", metavar="CARPETA", help="extrae en una carpeta nueva o vacía si todo pasa")
    args = parser.parse_args(argv)
    path = pathlib.Path(args.package)
    # Los bytes que se huellan son los mismos que se examinan y se extraen.
    data = path.read_bytes() if path.is_file() and path.stat().st_size <= MAX_ZIP else None
    published = args.sha256.strip().lower() if args.sha256 is not None else None
    files, problems = read_package(path, data)
    found = distribution(files, problems)
    line("FAIL" if found else "PASS", "DISTRIBUTION",
         "; ".join(found[:8]) if found else f"{len(files)} archivos; integridad interna, no acredita origen")
    failed, pending = bool(found), False
    if published is not None:
        same = data is not None and hashlib.sha256(data).hexdigest() == published
        failed |= not same
        line("PASS" if same else "FAIL", "PUBLISHED-SHA256", "coincide con la huella indicada (vale lo que el canal que la "
             "publicó; no prueba autoría)" if same else "la huella del ZIP no es la publicada")
    elif path.is_dir():
        line("N/A", "PUBLISHED-SHA256", "carpeta: la huella externa se compara con el ZIP antes de extraer")
    else:
        pending = True
        line("BLOCKED", "PUBLISHED-SHA256", "falta --sha256: sin la huella obtenida por un canal aparte no confíe ni "
             "extraiga el paquete")
    for name, wanted, check, good in (
            ("TECHNICAL", args.source, lambda: technical(files), "completo y coincide con las fuentes"),
            ("FROZEN", args.frozen, lambda: frozen(pathlib.Path(args.frozen)), "coincide con la lista")):
        if not wanted:
            line("NOT TESTED", name, "no se pidió")
            continue
        found = check()
        failed |= bool(found)
        line("FAIL" if found else "PASS", name, "; ".join(found[:8]) if found else good)
    line("NOT TESTED", "PRIVATE", "recursos excluidos: reservados al propietario, no se enumeran")
    if args.extract:
        if failed or pending or published is None:
            line("BLOCKED", "EXTRACT", "no se extrae nada: se exige ZIP, huella externa y todos los controles en PASS")
            pending = True
        else:
            found = extract(files, pathlib.Path(args.extract))
            failed |= bool(found)
            line("FAIL" if found else "PASS", "EXTRACT", found[0] if found else f"{len(files)} archivos en la carpeta pedida")
    return 2 if failed else 1 if pending else 0


if __name__ == "__main__":
    sys.exit(main())
