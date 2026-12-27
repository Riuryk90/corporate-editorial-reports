#!/usr/bin/env python3
"""Instalación AISLADA: comprueba el paquete contra MANIFEST.sha256, copia solo lo declarado a una carpeta nueva o vacía y
ejecuta el diagnóstico. No sobrescribe, no sigue enlaces y no toca configuración global, variables, registro ni rutas del
sistema. El manifiesto acredita integridad, no origen: antes de instalar, compare la huella SHA-256 del ZIP con la que su
responsable publique por un canal aparte.

Salida: 2 paquete no íntegro; 3 destino no admitido; si no, la del diagnóstico. Uso: python install.py DESTINO [--selftest]"""
import argparse
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MANIFEST = "MANIFEST.sha256"


def linked(path: str) -> bool:
    """Enlace simbólico o unión de Windows: escribir o leer a través de ellos saldría de la carpeta."""
    return os.path.islink(path) or getattr(os.path, "isjunction", lambda _p: False)(path)


def read_package() -> dict:
    """{ruta: bytes} de lo declarado y el propio manifiesto. ValueError si falta, sobra o cambió algo."""
    path = os.path.join(HERE, MANIFEST)
    if not os.path.isfile(path) or linked(path):
        raise ValueError(f"falta {MANIFEST}: instale desde el paquete construido")
    with open(path, "rb") as fh:
        manifest = fh.read()
    listed = {}
    for line in manifest.decode("utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        parts = match[2].split("/") if match else []
        if not match or match[2] in listed or any(p in ("", ".", "..") or set(p) & set('\\:') for p in parts):
            raise ValueError("el manifiesto tiene una línea no válida o repetida")
        listed[match[2]] = match[1]
    found = set()
    for folder, dirs, names in os.walk(HERE):
        for name in dirs + names:
            if linked(os.path.join(folder, name)):
                raise ValueError(f"el paquete contiene un enlace o una unión: {name}")
        dirs[:] = [d for d in dirs if d != "__pycache__"]      # no se copia
        found.update(os.path.relpath(os.path.join(folder, n), HERE).replace("\\", "/") for n in names)
    for label, names in (("sin declarar", found - set(listed) - {MANIFEST}), ("ausente", set(listed) - found)):
        if names:
            raise ValueError(f"archivo {label}: {', '.join(sorted(names)[:3])}")
    files = {MANIFEST: manifest}
    for name, digest in listed.items():
        with open(os.path.join(HERE, name), "rb") as fh:
            files[name] = fh.read()
        if hashlib.sha256(files[name]).hexdigest() != digest:
            raise ValueError(f"archivo alterado: {name}")
    return files


def refused(dest: str):
    """Motivo para no escribir en `dest`, o None."""
    if linked(dest):
        return "el destino es un enlace o una unión; indique la carpeta real."
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        return "el destino existe y no está vacío; no se sobrescribe."
    real, origin = (os.path.normcase(os.path.realpath(p)) for p in (dest, HERE))     # mayúsculas y uniones intermedias
    try:
        inside = os.path.commonpath([real, origin]) == origin
    except ValueError:
        inside = False
    return "el destino no puede estar dentro del paquete de origen." if inside else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", help="carpeta de destino (inexistente o vacía)")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    dest = os.path.abspath(args.dest)
    reason = refused(dest)
    if reason:
        print("ERROR:", reason, file=sys.stderr)
        return 3
    try:
        files = read_package()
    except (ValueError, OSError) as exc:
        print(f"ERROR: paquete no íntegro, no se instala nada: {exc}", file=sys.stderr)
        return 2
    try:
        for name, body in sorted(files.items()):
            target = os.path.join(dest, *name.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "xb") as fh:            # nunca sobrescribe
                fh.write(body)
    except OSError as exc:
        print(f"ERROR: no se pudo escribir en el destino; la copia quedó incompleta: {exc}", file=sys.stderr)
        return 3
    cer = os.path.join(dest, "scripts", "cer.py")
    py = [sys.executable, "-I", "-B", "-X", "utf8"]
    code = subprocess.run(py + [cer, "diagnose"]).returncode
    if code == 0 and args.selftest:
        code = subprocess.run(py + [cer, "selftest"]).returncode
        if code:
            print("La copia quedó instalada y diagnosticada; la autoprueba no se superó o no existe en esta distribución.")
    print("Instalado en:", dest, "| exit", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
