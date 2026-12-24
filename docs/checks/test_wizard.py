#!/usr/bin/env python3
"""Runs the Prompt Builder tests in headless Microsoft Edge and checks its output against the engine.

It serves a temporary copy of the wizard on 127.0.0.1 with wizard_tests.js added, so the published files are not touched.
Also opens the original index.html from disk (file://) to confirm that it works offline. Standard library only.
Usage: python -I -B -X utf8 docs/checks/test_wizard.py [--json FILE]
"""

import argparse
import base64
import functools
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import struct
import threading
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WIZARD = ROOT / "docs" / "wizard"
sys.path.insert(0, str(ROOT / "tools"))

import identity  # noqa: E402
import request_brief  # noqa: E402


class Quiet(http.server.SimpleHTTPRequestHandler):
    """Silent, and keeps the test page loading until the tests say they are done. Decoding the attached images is real
    asynchronous work, which a virtual-time dump would cut short: the DOM is dumped on the real load event instead."""
    finished = threading.Event()

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path not in ("/__hold", "/__done"):
            return super().do_GET()
        if self.path == "/__done":
            self.finished.set()
        else:
            self.finished.wait(180)
        self.send_response(204)
        self.end_headers()


def browser() -> str:
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        path = Path(base or "") / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if base and path.is_file():
            return str(path)
    found = shutil.which("msedge") or shutil.which("chromium") or shutil.which("google-chrome")
    if not found:
        raise SystemExit("BLOCKED: no Chromium-based browser found")
    return found


def dump(executable: str, url: str, profile: Path, *extra: str) -> str:
    command = [executable, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
               *extra, "--window-size=1400,900", "--dump-dom", url]
    return subprocess.run(command, capture_output=True, timeout=240).stdout.decode("utf-8", "replace")


def expected_brief(state: dict) -> dict:
    pages = state["other"] if state["pages"] == "other" else state["pages"]
    text = lambda key: re.sub(r"\s+", " ", re.sub("[«»]", " ", state[key])).strip() or None   # free text, kept as data
    return {"chart_style": state["style"], "content_pages": int(pages) if pages.isdigit() else None, "cover": state["cover"],
            "executive_index": state["contents"], "back_cover": state["back"], "title": text("title"),
            "organization": text("organisation"), "focus_entity": text("entity"),
            "imagery": "none" if state["photography"] == "none" else "conceptual",
            "photography": None if state["photography"] == "none" else state["preference"],
            "orientation": "landscape", "page_size": "Letter" if state.get("pageSize") == "letter" else "A4", "sector": None, "synthetic": False, "periods": 2, "avoid_imagery": []}


def engine_checks(data: dict, work: Path) -> list:
    wrong = []
    for case in data["requests"]:
        out = request_brief.interpret(case["text"])
        expected = expected_brief(case)
        got = {key: out["brief"][key] for key in expected}
        if got != expected or out["problems"] or out["unrecognized"] or out["brief"]["user_questions"]:
            wrong.append(f"{case['text']} -> {({k: v for k, v in got.items() if v != expected[k]})} {out['problems']} {out['unrecognized']}")
    results = [{"name": f"engine reads the request block as configured ({len(data['requests'])} cases)",
                "pass": bool(data["requests"]) and not wrong, "detail": " | ".join(wrong[:3])}]
    chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    logo = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 240, 80, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\x00" + b"\x0f\x51\x32" * 240) * 80)) + chunk(b"IEND", b""))
    for index, text in enumerate(data["identities"]):
        folder = work / f"identity{index}"
        folder.mkdir()
        profile = json.loads(text)
        (folder / profile["logo"]["path"]).write_bytes(logo)
        (folder / "identity.json").write_text(text, "utf-8")
        try:
            identity.load_identity(str(folder / "identity.json"))
            results.append({"name": "engine accepts the generated identity.json", "pass": True, "detail": ""})
        except Exception as error:  # the engine's own message is the useful part
            results.append({"name": "engine accepts the generated identity.json", "pass": False, "detail": f"{type(error).__name__}: {error}"})
    return results


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", type=Path, help="also write the results to this file")
    args = parser.parse_args(argv)
    executable = browser()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary:
        work = Path(temporary)
        site = work / "site"
        shutil.copytree(WIZARD, site)
        shutil.copy(Path(__file__).with_name("wizard_tests.js"), site / "wizard_tests.js")
        page = (site / "index.html").read_text("utf-8")
        added = '<img src="__hold" alt="" hidden>\n<script src="wizard_tests.js"></script>\n</body>'
        (site / "index.html").write_text(page.replace("</body>", added), "utf-8")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(site)))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            dom = dump(executable, f"http://127.0.0.1:{server.server_address[1]}/index.html", work / "profile-http")
        finally:
            server.shutdown()
            server.server_close()
        found = re.search(r'<pre id="test-results">([^<]*)</pre>', dom)
        if not found:
            print("FAIL: the test script left no results")
            return 1
        payload = json.loads(base64.b64decode(found[1]).decode("utf-8"))
        results = payload["results"] + engine_checks(payload["data"], work)
        offline = dump(executable, (WIZARD / "index.html").as_uri(), work / "profile-file", "--virtual-time-budget=60000")
        results.append({"name": "opens from disk (file://) with scripts, data and prompt",
                        "pass": all(s in offline for s in ('id="nav-context"', 'id="industry"', 'value="management"')), "detail": ""})
    failed = [r for r in results if not r["pass"]]
    for r in failed:
        print(f"FAIL  {r['name']}: {r['detail']}")
    print(f"{len(results) - len(failed)} PASS, {len(failed)} FAIL — {executable}")
    if args.json:
        args.json.write_text(json.dumps(results, ensure_ascii=False, indent=1), "utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
