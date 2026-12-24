"""Armado y verificación del paquete (CER-RELEASE-CLOSURE-01, B4.4). Solo en el repositorio: no viaja en el paquete."""

import contextlib
import io
import os
import pathlib
import sys
import tempfile
import time
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packaging"))

import build_package as bp  # noqa: E402
import verify_package as vp  # noqa: E402


def run(main, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(args))
    return code, out.getvalue()


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = pathlib.Path(cls.tmp.name)
        for name in ("a", "b"):
            run(bp.main, "--out", str(cls.root / name), "--zip")
            time.sleep(2.1)                  # la fecha de un ZIP tiene grano de dos segundos
        cls.zip = cls.root / "a" / f"{bp.NAME}.zip"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_same_content_gives_the_same_bytes(self):
        self.assertEqual(self.zip.read_bytes(), (self.root / "b" / f"{bp.NAME}.zip").read_bytes())

    def test_the_built_package_verifies(self):
        code, text = run(vp.main, str(self.zip), "--source")
        self.assertEqual(code, 0, text)
        self.assertIn("NOT TESTED PRIVATE", text)

    def test_tampering_and_unsafe_entries_fail(self):
        with zipfile.ZipFile(self.zip) as source:
            entries = {n: source.read(n) for n in source.namelist()}
        for label, change, expected in (
                ("alterado", {f"{bp.NAME}/SKILL.md": b"otra cosa"}, "huella distinta"),
                ("de más", {f"{bp.NAME}/engine/tools/extra.py": b""}, "fuera de la lista positiva"),
                ("fuera", {"../fuera.txt": b""}, "ruta no admitida"),
                ("privado", {f"{bp.NAME}/SKILL.md": b"C:\\Users\\alguien\\x"}, "posible dato privado")):
            target = self.root / f"{label}.zip"
            with zipfile.ZipFile(target, "w") as archive:
                for name, body in {**entries, **change}.items():
                    archive.writestr(name, body)
            code, text = run(vp.main, str(target))
            self.assertEqual(code, 2, label)
            self.assertIn(expected, text, label)

    def test_frozen_list_and_published_digest(self):
        listing = self.root / "a" / "CONGELADA.sha256"
        listing.write_text(f"{'0' * 64}  {bp.NAME}.zip\n", "utf-8")
        code, text = run(vp.main, str(self.zip), "--frozen", str(listing), "--sha256", "0" * 64)
        self.assertEqual(code, 2)
        self.assertIn("alterado", text)
        self.assertIn("no es la publicada", text)

    def test_an_undeclared_source_file_stops_the_build(self):
        original = bp.SKILL_FILES
        bp.SKILL_FILES = original[1:]
        try:
            with self.assertRaises(SystemExit) as stop:
                bp.build(self.root / "c")
        finally:
            bp.SKILL_FILES = original
        self.assertIn("lista positiva", str(stop.exception))


if __name__ == "__main__":
    unittest.main()
