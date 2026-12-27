#!/usr/bin/env python3
"""Checks the public documentation: relative links and anchors, English/Spanish parity and forbidden content.

Usage: python -I -B -X utf8 docs/checks/check_docs.py
Standard library only. It reads files; it changes nothing.
"""

import re
import subprocess
import sys
import zipfile
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
PAIRS = [("README.md", "README.es.md")] + [(f"docs/{n}.md", f"docs/{n}.es.md") for n in ("GALLERY", "PROMPT-LIBRARY", "CAPABILITIES", "PUBLISHING")]
EXTRA = ["ROADMAP.md", "docs/README.md"]
SITE = ["docs/index.html", "docs/es.html"]
PUBLIC_TREES = ["docs/wizard", "docs/brand", "docs/gallery", "docs/prompts", "docs/checks", "docs/site", "docs/downloads",
                "examples/gallery"]
TEXT = {".md", ".js", ".html", ".css", ".svg", ".py", ".json", ".txt", ".csv"}
# Built from pieces so that this file does not contain what it forbids.
FORBIDDEN = {"style reference name": r"\b(" + "KP" + "MG|" + "Ét" + r"er)\b", "user profile path": r"[A-Za-z]:[\\/]Users[\\/]",
             "e-mail address": r"[\w.+-]+@(?!users\.noreply)[\w-]+\.(com|cl|net|org)\b", "private photo source": "En" + "vato",
             "private folder": r"(assets-" + r"reference|_pri" + r"vate)[\\/]"}


def slug(heading: str) -> str:
    text = re.sub(r"`|\*|<[^>]+>", "", heading.strip().lower())
    return "".join(c for c in text if c.isalnum() or c in " -_").replace(" ", "-")


def prose(text: str) -> str:
    """Markdown without fenced blocks, so that example links and '#' comments are not read as content."""
    return re.sub(r"^(```|~~~).*?^\1\s*$", "", text, flags=re.M | re.S)


def anchors(path: Path) -> set:
    text = prose(path.read_text("utf-8"))
    found, seen = set(re.findall(r'<a id="([^"]+)"', text)), {}
    for heading in re.findall(r"^#{1,6}\s+(.+)$", text, re.M):
        name = slug(heading)
        found.add(name if name not in seen else f"{name}-{seen[name]}")
        seen[name] = seen.get(name, 0) + 1
    return found


def links(path: Path) -> list:
    text = prose(path.read_text("utf-8"))
    return re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:href|src|srcset)="([^"]+)"', text)


def check_links(names: list) -> list:
    problems = []
    for name in names:
        source = ROOT / name
        for target in links(source):
            if re.match(r"(https?:|mailto:)", target):
                continue
            part, _, anchor = target.partition("#")
            path = (source.parent / unquote(part)).resolve() if part else source
            if not path.exists():
                problems.append(f"{name}: broken link {target}")
            elif anchor and path.suffix == ".md" and anchor not in anchors(path):
                problems.append(f"{name}: missing anchor {target}")
    return problems


def check_site() -> list:
    """Both pages match their source, every in-page anchor exists and no private trace travels inside a download."""
    problems = []
    build = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "docs" / "site" / "build_site.py"), "--check"],
                           capture_output=True, text=True)
    if build.returncode:
        problems.append("docs/site/build_site.py --check: regenerate the pages")
    for name in SITE:
        text = (ROOT / name).read_text("utf-8")
        ids = set(re.findall(r'id="([^"]+)"', text))
        problems += [f"{name}: missing anchor #{a}" for a in re.findall(r'href="#([^"]+)"', text) if a not in ids]
    private = re.compile(rb"[A-Za-z]:[\\/]Users[\\/]|assets-reference")
    for path in sorted((ROOT / "docs" / "downloads").iterdir()):
        data = path.read_bytes()
        if path.suffix == ".zip":
            with zipfile.ZipFile(path) as archive:
                data = b"".join(archive.read(n) for n in archive.namelist())
        if private.search(data):
            problems.append(f"{path.relative_to(ROOT).as_posix()}: private path")
    return problems


def shape(path: Path) -> dict:
    text = path.read_text("utf-8")
    body = prose(text)
    return {"headings": [len(h) for h in re.findall(r"^(#{1,6})\s", body, re.M)], "code blocks": len(re.findall(r"^```", text, re.M)),
            "table rows": len(re.findall(r"^\|", body, re.M)), "images": len(re.findall(r"<img |!\[", body))}


def check_parity() -> list:
    problems = []
    for english, spanish in PAIRS:
        a, b = shape(ROOT / english), shape(ROOT / spanish)
        problems += [f"{english} / {spanish}: different {key}" for key in a if a[key] != b[key]]
        for name, other in ((english, spanish), (spanish, english)):
            top = "\n".join((ROOT / name).read_text("utf-8").splitlines()[:20])
            if Path(other).name not in top:
                problems.append(f"{name}: no language selector near the top")
    return problems


def public_files() -> list:
    found = [ROOT / n for pair in PAIRS for n in pair] + [ROOT / n for n in EXTRA + SITE]
    for tree in PUBLIC_TREES:
        found += [p for p in (ROOT / tree).rglob("*") if p.is_file()]
    return found


def check_content() -> list:
    problems = []
    for path in public_files():
        if path.suffix.lower() not in TEXT:
            continue
        text = path.read_text("utf-8")
        for label, pattern in FORBIDDEN.items():
            if re.search(pattern, text, re.I if label != "style reference name" else 0):
                problems.append(f"{path.relative_to(ROOT).as_posix()}: {label}")
    return problems


def check_wizard_code() -> list:
    """The wizard must not build HTML from text, talk to the network or store anything."""
    banned = r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function|\bfetch\(|XMLHttpRequest|WebSocket|sendBeacon|" \
             r"localStorage|sessionStorage|indexedDB|document\.cookie|https?://(?!www\.w3\.org)"
    problems = []
    for path in sorted((ROOT / "docs" / "wizard").rglob("*")):
        if path.suffix in {".js", ".html", ".css", ".svg"} and re.search(banned, path.read_text("utf-8")):
            problems.append(f"{path.relative_to(ROOT).as_posix()}: {re.search(banned, path.read_text('utf-8'))[0]}")
    return problems


def check_images() -> list:
    """Every gallery image is used, and no image carries embedded metadata."""
    text = "".join((ROOT / f"docs/{n}").read_text("utf-8") for n in ("GALLERY.md", "GALLERY.es.md"))
    problems = []
    for path in sorted((ROOT / "docs").rglob("*")):
        if path.suffix.lower() not in {".png", ".jpg"} or "publication-dossier" in path.parts:
            continue
        data = path.read_bytes()
        if any(marker in data for marker in (b"Exif\x00\x00", b"http://ns.adobe.com/xap", b"eXIf", b"tEXt", b"iTXt")):
            problems.append(f"{path.relative_to(ROOT).as_posix()}: embedded metadata")
        if path.parent.name == "img" and path.name not in text:
            problems.append(f"{path.relative_to(ROOT).as_posix()}: unused gallery image")
    return problems


def main() -> int:
    names = [n for pair in PAIRS for n in pair] + EXTRA + SITE
    groups = [("site", check_site()), ("links and anchors", check_links(names)), ("bilingual parity", check_parity()), ("public content", check_content()),
              ("wizard code", check_wizard_code()), ("images", check_images())]
    for label, problems in groups:
        print(f"{'FAIL' if problems else 'PASS'}  {label}")
        for problem in problems:
            print(f"      {problem}")
    count = sum(len(links(ROOT / n)) for n in names)
    print(f"{len(names)} documents, {count} links, {len(public_files())} public files")
    return 1 if any(problems for _, problems in groups) else 0


if __name__ == "__main__":
    sys.exit(main())
