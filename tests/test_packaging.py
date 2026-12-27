"""Armado y verificación del paquete (CER-RELEASE-CLOSURE-01, B4.4). Solo en el repositorio: no viaja en el paquete."""

import contextlib
import hashlib
import io
import os
import pathlib
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packaging"))

import build_package as bp  # noqa: E402
import verify_package as vp  # noqa: E402


def run(main, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = main(list(args))
    return code, out.getvalue()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def link_dir(target, link):
    """Unión de Windows (sin privilegios) o enlace simbólico en otros sistemas."""
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def unlink_dir(link):
    (os.rmdir if sys.platform == "win32" else os.unlink)(link)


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
        # RA-09: un ZIP solo se da por bueno con la huella obtenida por fuera; antes bastaba su propio manifiesto.
        code, text = run(vp.main, str(self.zip), "--source", "--sha256", digest(self.zip))
        self.assertEqual(code, 0, text)
        self.assertIn("NOT TESTED PRIVATE", text)
        self.assertIn("no prueba autoría", text)

    def test_without_the_published_digest_nothing_is_trusted_or_extracted(self):
        dest = self.root / "sin-huella"
        code, text = run(vp.main, str(self.zip), "--source", "--extract", str(dest))
        self.assertEqual(code, 1, text)
        self.assertIn("BLOCKED    PUBLISHED-SHA256", text)
        self.assertIn("BLOCKED    EXTRACT", text)
        self.assertFalse(dest.exists())

    def test_extraction_requires_every_check(self):
        for label, extra in (("huella", ("--sha256", "0" * 64)),
                             ("congelada", ("--sha256", digest(self.zip), "--frozen", "LISTA"))):
            if label == "congelada":
                listing = self.root / "mala.sha256"
                listing.write_text(f"{'0' * 64}  a/{bp.NAME}.zip\n", "utf-8")
                extra = (*extra[:3], str(listing))
            dest = self.root / f"no-{label}"
            code, text = run(vp.main, str(self.zip), *extra, "--extract", str(dest))
            self.assertEqual(code, 2, text)
            self.assertFalse(dest.exists(), label)
        dest = self.root / "extraído ñ 100% #1"
        code, text = run(vp.main, str(self.zip), "--sha256", digest(self.zip).upper(), "--extract", str(dest))
        self.assertEqual(code, 0, text)
        self.assertEqual((dest / bp.NAME / "SKILL.md").read_bytes(), bp.payload("SKILL.md"))
        code, text = run(vp.main, str(self.zip), "--sha256", digest(self.zip), "--extract", str(dest))
        self.assertEqual(code, 2, text)
        self.assertIn("no está vacío", text)

    def _rezip(self, label, mutate=None, extra=()):
        """Copia del ZIP con metadatos alterados o entradas añadidas."""
        target = self.root / f"{label}.zip"
        with zipfile.ZipFile(self.zip) as source, zipfile.ZipFile(target, "w") as archive:
            for old in source.infolist():
                info = zipfile.ZipInfo(old.filename, date_time=old.date_time)
                info.create_system, info.external_attr = 3, 0o100644 << 16
                if mutate and old.filename == f"{bp.NAME}/NOTICE.md":
                    mutate(info)
                archive.writestr(info, source.read(old))
            for name, body, method in extra:
                info = zipfile.ZipInfo("x")
                info.filename, info.external_attr, info.compress_type = name, 0o100644 << 16, method
                archive.writestr(info, body)
        return target

    def test_only_regular_portable_entries_are_accepted(self):
        def attr(value):
            return lambda info: setattr(info, "external_attr", value)

        cases = [(label, self._rezip(label, attr(value)), expected) for label, value, expected in (
            ("enlace", (stat.S_IFLNK | 0o777) << 16, "no es un archivo regular"),
            ("tubería", (stat.S_IFIFO | 0o644) << 16, "no es un archivo regular"),
            ("dispositivo", (stat.S_IFCHR | 0o644) << 16, "no es un archivo regular"),
            ("setuid", (stat.S_IFREG | 0o4755) << 16, "permisos especiales"),
            ("reanálisis", (0o100644 << 16) | 0x400, "reanálisis"))]
        encrypted = self._rezip("cifrada")
        raw = bytearray(encrypted.read_bytes())
        raw[raw.index(b"PK\x01\x02") + 8] |= 1                 # marca de cifrado en el índice central
        encrypted.write_bytes(bytes(raw))
        cases.append(("cifrada", encrypted, "entrada cifrada"))
        stored, top = zipfile.ZIP_STORED, f"{bp.NAME}/"
        for label, name, expected in (
                ("absoluta", "/x.md", "ruta absoluta"), ("unidad", "C:/x.md", "no admitido en Windows"),
                ("flujo", top + "SKILL.md:oculto", "no admitido en Windows"), ("barra", top + "scripts\\x.py", "barra invertida"),
                ("travesía", top + "../x.md", "relativo"), ("punto", top + "scripts/cer.py.", "punto o espacio"),
                ("espacio", top + "scripts /x.py", "punto o espacio"), ("control", top + "a\x01b.md", "carácter de control"),
                ("reservado", top + "engine/con.py", "reservado"), ("reservado2", top + "LPT1 .txt", "reservado"),
                ("directorio", top + "vacio/", "directorio"), ("fuera", "otra/x.md", "fuera de la carpeta"),
                ("mayúsculas", top + "notice.md", "rutas repetidas")):
            cases.append((label, self._rezip(label, extra=[(name, b"x", stored)]), expected))
        cases.append(("nfc", self._rezip("nfc", extra=[(top + "\u00e9.md", b"", stored), (top + "e\u0301.md", b"", stored)]),
                      "rutas repetidas"))
        cases.append(("bomba", self._rezip("bomba", extra=[(top + "b.md", b" " * (3 << 20), zipfile.ZIP_DEFLATED)]),
                      "razón de compresión"))
        cases.append(("enorme", self._rezip("enorme", extra=[(top + "c.md", b" " * (5 << 20), stored)]), "tamaño desmesurado"))
        prefixed = self.root / "antepuesto.zip"
        prefixed.write_bytes(b"MZ-programa" + self.zip.read_bytes())
        cases.append(("antepuesto", prefixed, "antepuestos"))
        for label, target, expected in cases:
            with self.subTest(label), mock.patch.object(zipfile.ZipFile, "read", side_effect=AssertionError("descomprimió")):
                # Ni con su propia huella: la forma de las entradas se rechaza antes de descomprimir nada.
                dest = self.root / f"x-{label}"
                code, text = run(vp.main, str(target), "--sha256", digest(target), "--extract", str(dest))
                self.assertEqual(code, 2, text)
                self.assertIn(expected, text)
                self.assertFalse(dest.exists())

    def test_a_damaged_or_foreign_file_fails_without_traceback(self):
        target = self.root / "roto.zip"
        for body in (b"no es un zip", self.zip.read_bytes()[:-40], b""):
            target.write_bytes(body)
            code, text = run(vp.main, str(target))
            self.assertEqual(code, 2, text)
            self.assertIn("FAIL       DISTRIBUTION", text)

    def test_the_manifest_is_strict_and_the_package_complete(self):
        with zipfile.ZipFile(self.zip) as source:
            entries = {n[len(bp.NAME) + 1:]: source.read(n) for n in source.namelist()}
        lines = entries.pop("MANIFEST.sha256")
        for label, manifest, expected in (
                ("repetida", lines + lines.splitlines(True)[0], "repetida en el manifiesto"),
                ("travesía", lines + f"{'0' * 64}  ../x\n".encode(), "línea no válida"),
                ("rota", lines + b"sin formato\n", "línea no válida"),
                ("truncado", lines[:-1], "truncado"), ("binario", b"\xff\xfe", "ilegible")):
            found = vp.distribution({**entries, "MANIFEST.sha256": manifest}, [])
            self.assertIn(expected, "; ".join(found), label)
        # Un archivo quitado y el manifiesto rehecho es íntegro por dentro, pero el paquete está incompleto.
        entries.pop("engine/tools/claims.py")
        entries["MANIFEST.sha256"] = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in sorted(entries.items())).encode()
        self.assertEqual(vp.distribution(entries, []), [])
        self.assertEqual(vp.technical(entries), ["falta en el paquete: engine/tools/claims.py"])

    def test_a_package_folder_admits_no_links_nor_loose_bytecode(self):
        folder = self.root / "carpeta"
        shutil.copytree(self.root / "a" / bp.NAME, folder)
        outside = self.root / "ajeno"
        outside.mkdir()
        (outside / "x.md").write_text("ficticio", "utf-8")
        link_dir(outside, folder / "union")
        try:
            code, text = run(vp.main, str(folder))
        finally:
            unlink_dir(folder / "union")
        self.assertEqual(code, 2, text)
        self.assertIn("enlace o unión", text)
        cache = folder / "engine" / "tools" / "__pycache__"
        cache.mkdir()
        (cache / "claims.pyc").write_bytes(b"\x00")
        code, text = run(vp.main, str(folder))
        self.assertEqual(code, 2, text)
        self.assertIn("claims.pyc", text)

    def test_a_kept_package_is_never_rebuilt_over(self):
        kept = self.root / "repo" / "experiments" / "congelada"
        (kept / bp.NAME).mkdir(parents=True)
        with mock.patch.object(bp, "ROOT", self.root / "repo"), self.assertRaises(SystemExit) as stop:
            bp.main(["--out", str(kept)])
        self.assertIn("conservado", str(stop.exception))
        self.assertEqual(list((kept / bp.NAME).iterdir()), [])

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


def other_interpreter():
    """Otro Python ≥ 3.12 con distinta versión menor, si el equipo lo tiene."""
    mine = f"{sys.version_info[0]}.{sys.version_info[1]}"
    for name in ("python3.14", "python3.13", "python3.12", "python3", "python"):
        path = shutil.which(name)
        if path:
            done = subprocess.run([path, "-I", "-c", "import sys;print('%d.%d' % sys.version_info[:2])"],
                                  capture_output=True, text=True, timeout=60)
            found = done.stdout.strip()
            if done.returncode == 0 and found != mine and tuple(map(int, found.split("."))) >= (3, 12):
                return path
    return None


class Plugin(unittest.TestCase):
    """El plugin versionado es el que generan las fuentes: nadie lo edita a mano ni se queda atrás."""

    def test_the_versioned_plugin_matches_the_sources(self):
        import build_plugin
        self.assertEqual(build_plugin.differences(), [])


class Reproducible(unittest.TestCase):
    """RA-13: los mismos textos dan el mismo ZIP con LF o CRLF y con otro intérprete (otra zlib)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = pathlib.Path(cls.tmp.name)
        for part in ("skill", "tools", "tests", "packaging"):     # una sola instantánea: de ella salen ambas variantes
            shutil.copytree(bp.ROOT / part, cls.root / "lf" / part, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for path in (cls.root / "lf").rglob("*"):
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
        shutil.copytree(cls.root / "lf", cls.root / "crlf")
        for path in (cls.root / "crlf").rglob("*"):
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def build(self, eol, python, *extra):
        out = pathlib.Path(tempfile.mkdtemp(dir=self.root, prefix="salida ñ 100% #"))
        done = subprocess.run([python, "-I", "-B", "-X", "utf8", str(self.root / eol / "packaging" / "build_package.py"),
                               "--out", str(out), "--zip", *extra], capture_output=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr.decode("utf-8", "replace"))
        return out / f"{bp.NAME}.zip"

    def test_line_endings_of_the_working_copy_do_not_matter(self):
        for extra in ((), ("--sin-ejemplos",)):
            lf, crlf = self.build("lf", sys.executable, *extra), self.build("crlf", sys.executable, *extra)
            self.assertEqual(digest(lf), digest(crlf), extra)
            with zipfile.ZipFile(crlf) as archive:
                for info in archive.infolist():
                    self.assertNotIn(b"\r\n", archive.read(info), info.filename)
                    self.assertEqual((info.compress_type, info.date_time, info.create_system, info.external_attr),
                                     (zipfile.ZIP_STORED, bp.FIXED_DATE, 3, 0o100644 << 16), info.filename)

    def test_another_interpreter_gives_the_same_bytes(self):
        python = other_interpreter()
        if not python:
            self.skipTest("NOT TESTED: no hay otro Python 3.12 o posterior")
        for extra in ((), ("--sin-ejemplos",)):
            self.assertEqual(digest(self.build("lf", sys.executable, *extra)), digest(self.build("crlf", python, *extra)), extra)


class Installer(unittest.TestCase):
    """El instalador que viaja en el paquete; el diagnóstico (con navegador) se sustituye por un doble."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        cls.root = pathlib.Path(cls.tmp.name)
        run(bp.main, "--out", str(cls.root / "origen ñ % #"))
        cls.package = cls.root / "origen ñ % #" / bp.NAME

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.work = pathlib.Path(tempfile.mkdtemp(dir=self.root))
        self.copy = self.work / "paquete con espacio"
        shutil.copytree(self.package, self.copy)

    def install(self, dest):
        ran = []
        done = subprocess.CompletedProcess([], 0)
        with mock.patch.object(subprocess, "run", side_effect=lambda cmd, **_kw: ran.append(cmd) or done):
            code, text = run(runpy.run_path(str(self.copy / "install.py"))["main"], str(dest))
        return code, text, ran

    def test_installs_exactly_the_manifest_into_an_awkward_path(self):
        dest = self.work / "destino ñ 100% #1 日本"
        (self.copy / "engine" / "tools" / "__pycache__").mkdir()
        (self.copy / "engine" / "tools" / "__pycache__" / "x.pyc").write_bytes(b"x")
        code, text, ran = self.install(dest)
        self.assertEqual(code, 0, text)
        self.assertEqual(len(ran), 1)
        self.assertEqual(vp.distribution(*vp.read_package(dest)), [])
        self.assertFalse((dest / "engine" / "tools" / "__pycache__").exists())

    def test_a_package_that_does_not_match_its_manifest_is_not_installed(self):
        def alter():
            (self.copy / "NOTICE.md").write_text("otra cosa", "utf-8")

        def plant():
            (self.copy / "scripts" / "hashlib_extra.py").write_text("x = 1\n", "utf-8")

        def lose():
            (self.copy / "NOTICE.md").unlink()

        def escape():
            manifest = self.copy / "MANIFEST.sha256"
            (self.work / "fuera.txt").write_text("ficticio", "utf-8")
            manifest.write_bytes(manifest.read_bytes() + f"{digest(self.work / 'fuera.txt')}  ../fuera.txt\n".encode())

        def unsigned():
            (self.copy / "MANIFEST.sha256").unlink()

        for change in (alter, plant, lose, escape, unsigned):
            with self.subTest(change.__name__):
                shutil.rmtree(self.copy)
                shutil.copytree(self.package, self.copy)
                change()
                dest = self.work / f"d-{change.__name__}"
                code, text, ran = self.install(dest)
                self.assertEqual(code, 2, text)
                self.assertEqual(ran, [])
                self.assertFalse(dest.exists())

    def test_nothing_is_overwritten_nor_reached_through_links(self):
        occupied = self.work / "ocupado"
        occupied.mkdir()
        (occupied / "SKILL.md").write_text("mío", "utf-8")
        real = self.work / "real"
        real.mkdir()
        link_dir(real, self.work / "enlace")
        link_dir(self.copy / "references", self.work / "hacia-dentro")
        inside = pathlib.Path(str(self.copy).upper() if sys.platform == "win32" else str(self.copy)) / "NUEVO"
        try:
            for label, dest in (("ocupado", occupied), ("archivo", occupied / "SKILL.md"), ("unión", self.work / "enlace"),
                                ("dentro", inside), ("dentro por unión", self.work / "hacia-dentro" / "n")):
                with self.subTest(label):
                    code, text, ran = self.install(dest)
                    self.assertEqual(code, 3, text)
                    self.assertEqual(ran, [])
        finally:
            unlink_dir(self.work / "enlace")
            unlink_dir(self.work / "hacia-dentro")
        self.assertEqual((occupied / "SKILL.md").read_text("utf-8"), "mío")
        self.assertEqual(list(real.iterdir()), [])
        self.assertFalse((self.copy / "NUEVO").exists())

    def test_a_link_inside_the_package_is_refused(self):
        outside = self.work / "ajeno"
        outside.mkdir()
        (outside / "secreto.txt").write_text("ficticio", "utf-8")
        link_dir(outside, self.copy / "union")
        try:
            code, text, ran = self.install(self.work / "d")
        finally:
            unlink_dir(self.copy / "union")
        self.assertEqual(code, 2, text)
        self.assertEqual(ran, [])
        self.assertFalse((self.work / "d").exists())


if __name__ == "__main__":
    unittest.main()
