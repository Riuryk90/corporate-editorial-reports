#!/usr/bin/env python3
"""Instalación AISLADA: copia la carpeta del paquete a un destino vacío y ejecuta el diagnóstico (que verifica
MANIFEST.sha256). No toca configuración global, variables, registro ni rutas del sistema. Uso: python install.py DESTINO [--selftest]"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dest", help="carpeta de destino (inexistente o vacía)")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args(argv)
    dest = os.path.abspath(args.dest)
    if os.path.exists(dest) and (not os.path.isdir(dest) or os.listdir(dest)):
        print("ERROR: el destino existe y no está vacío; no se sobrescribe.", file=sys.stderr)
        return 3
    try:
        inside = os.path.commonpath([dest, HERE]) == HERE
    except ValueError:
        inside = False
    if inside:
        print("ERROR: el destino no puede estar dentro del paquete de origen.", file=sys.stderr)
        return 3
    shutil.copytree(HERE, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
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
