#!/usr/bin/env python3
"""Rebuild the public gallery from synthetic sources only.

The script packages the Skill into a temporary folder, draws its own abstract illustrations (no third-party material),
builds every case with the packaged Skill, renders the pages with the local browser and writes a small selection of them
to `docs/gallery/img/`. Nothing in the engine is modified.

Usage:  python -I -B -X utf8 docs/gallery/build_gallery.py [--work DIR] [--only CASE ...]
Needs:  Python 3.12+, Pillow and Microsoft Edge.
"""

import argparse
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SOURCES = ROOT / "examples" / "gallery"
OUT = HERE / "img"
PY = [sys.executable, "-I", "-B", "-X", "utf8"]
SIZE = (2400, 1600)
WIDTH = 960                      # published page width in pixels
FULL_COLOUR = {"cover-image", "cover-split", "back-image", "identity-cover", "identity-back"}   # pages with imagery

# name -> (top colour, bottom colour, drawing, concepts, subjects)
ART = {
    "horizon": ("#c9d6dc", "#1b3a4b", "hills", ["vision", "camino", "horizonte", "panorama", "portada"], ["ciudad"]),
    "towers": ("#d8d3c8", "#20303c", "towers", ["estabilidad", "solidez", "cierre", "horizonte"], ["arquitectura"]),
    "ridges": ("#cfe0dc", "#1f3d34", "hills", ["panorama", "vision", "cierre"], ["montana", "lago"]),
    "path": ("#e4d9c8", "#2a3a33", "path", ["camino", "vision", "horizonte"], ["camino", "sendero"]),
    "balance": ("#e2e5ea", "#1d2b53", "circles", ["equilibrio", "precision"], []),
    "network": ("#dfe7e4", "#14323f", "network", ["colaboracion", "riesgo", "precision"], []),
}

# name -> how to build it. `package` = example shipped inside the Skill; otherwise a folder of examples/gallery.
CASES = {
    "premium": {"package": "benchmark", "photos": True, "plan": {"cover": {"style": "full"}, "back": {"style": "panel"}}},
    "editorial": {"package": "benchmark", "photos": True, "style": "editorial"},
    "classic": {"package": "benchmark", "photos": True, "style": "classic"},
    "cover-split": {"package": "benchmark", "photos": True, "plan": {"cover": {"style": "split"}, "back": {"style": "panel"}}},
    "cover-type": {"package": "benchmark", "plan": {"cover": {"style": "type"}, "back": {"style": "light"}}},
    "series": {"package": "serie-trimestral"},
    "statement": {"package": "estado-financiero"},
    "banking": {"folder": "banking-peers", "photos": True},
    "tourism": {"folder": "tourism-hostels", "photos": True},
    "logistics": {"folder": "logistics-operations"},
    "technology": {"folder": "it-infrastructure"},
    "sustainability": {"folder": "sustainability-food", "originals": ["memoria.txt"]},
    "education": {"folder": "education-school"},
}


def run(args, ok=(0,)):
    done = subprocess.run(PY + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode not in ok:
        print(done.stdout[-4000:])
        print(done.stderr[-2000:])
        raise SystemExit(f"failed ({done.returncode}): {args[0]}")
    return done


def mix(a: str, b: str, t: float) -> tuple:
    first, second = (tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (a, b))
    return tuple(round(x + (y - x) * t) for x, y in zip(first, second))


def draw(top: str, bottom: str, kind: str) -> Image.Image:
    """An abstract composition. It is not a photograph and depicts no real place."""
    width, height = SIZE
    image = Image.new("RGB", SIZE)
    pen = ImageDraw.Draw(image)
    for y in range(height):
        pen.line([(0, y), (width, y)], fill=mix(top, bottom, (y / height) ** 1.6 * 0.55))
    accent = "#c08448"
    if kind == "hills":
        pen.ellipse([1500, 260, 1860, 620], fill=accent)
        for layer, (base, amp) in enumerate(((760, 190), (960, 150), (1180, 120), (1370, 80))):
            points = [(0, height)]
            for i in range(0, 13):
                x = i * width / 12
                points.append((x, base + amp * (((i * (layer + 3)) % 5) - 2) / 2))
            points.append((width, height))
            pen.polygon(points, fill=mix(top, bottom, 0.45 + layer * 0.18))
    elif kind == "towers":
        for i, tall in enumerate((520, 860, 700, 1080, 640, 940, 560, 780)):
            x = 130 + i * 275
            pen.rectangle([x, height - tall, x + 215, height], fill=mix(top, bottom, 0.55 + (i % 4) * 0.13))
            for row in range(height - tall + 60, height - 80, 90):
                pen.rectangle([x + 36, row, x + 179, row + 22], fill=mix(top, bottom, 0.35))
        pen.rectangle([0, 1540, width, height], fill=bottom)
    elif kind == "path":
        pen.ellipse([1070, 430, 1330, 690], fill=accent)
        pen.polygon([(0, 720), (width, 640), (width, height), (0, height)], fill=mix(top, bottom, 0.75))
        pen.polygon([(1180, 700), (1240, 700), (1780, height), (540, height)], fill=mix(top, bottom, 0.18))
        for y, w, h in ((790, 8, 34), (900, 14, 62), (1060, 22, 110), (1300, 36, 180)):
            pen.rectangle([1210 - w, y, 1210 + w, y + h], fill=bottom)
    elif kind == "circles":
        pen.line([(180, 1000), (2220, 820)], fill=bottom, width=26)
        pen.ellipse([330, 470, 810, 950], fill=mix(top, bottom, 0.8))
        pen.ellipse([1590, 360, 2070, 840], outline=bottom, width=30)
        pen.ellipse([1740, 510, 1920, 690], fill=accent)
        pen.polygon([(1200, 915), (1040, 1250), (1360, 1250)], fill=bottom)
    else:                                                                  # network
        nodes = [(300, 420), (760, 250), (1180, 620), (1650, 330), (2110, 560), (520, 960), (1020, 1220), (1530, 980),
                 (2020, 1190), (260, 1340)]
        links = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 2), (5, 6), (6, 7), (7, 2), (7, 4), (7, 8), (8, 4), (9, 5), (9, 6)]
        for a, b in links:
            pen.line([nodes[a], nodes[b]], fill=mix(top, bottom, 0.7), width=12)
        for i, (x, y) in enumerate(nodes):
            r = 92 if i in (2, 7) else 54
            pen.ellipse([x - r, y - r, x + r, y + r], fill=accent if i == 2 else bottom)
    return image


def make_art(cer: Path, work: Path) -> Path:
    folder = work / "art"
    folder.mkdir(parents=True, exist_ok=True)
    for name, (top, bottom, kind, _concepts, _subjects) in ART.items():
        draw(top, bottom, kind).save(folder / f"{name}.jpg", quality=92)
    catalog = work / "catalog.json"
    run([cer, "catalog", folder, "--out", catalog])
    doc = json.loads(catalog.read_text("utf-8"))
    for item in doc["photos"]:
        _top, _bottom, _kind, concepts, subjects = ART[Path(item["file"]).stem]
        item.update(concepts=concepts, subjects=subjects, tags=[], people="ninguna", authenticity="editorial",
                    functions=["identidad", "estrategica", "operacion", "humana"], cliches=[], focal=[0.5, 0.55],
                    license="Ilustración abstracta generada por el proyecto para esta galería", distribution=True,
                    reviewed=True)
    catalog.write_text(json.dumps(doc, ensure_ascii=False, indent=1), "utf-8")
    measured = work / "catalog-measured.json"
    run([cer.parent.parent / "engine" / "tools" / "art_direction.py", "measure", catalog, "--out", measured])
    return measured


def prepare(name: str, spec: dict, package: Path, work: Path) -> tuple:
    """Copy the case inputs into the work folder; return (command arguments, output folder)."""
    folder = work / "cases" / name
    shutil.rmtree(folder, ignore_errors=True)
    if "package" in spec:
        shutil.copytree(package / "examples" / spec["package"], folder)
        request = folder / "solicitud.txt"
        data = sorted(p for p in folder.glob("*.txt") if p.name != "solicitud.txt")
    else:
        shutil.copytree(SOURCES / spec["folder"], folder)
        request = folder / "request.txt"
        data = sorted(p for p in (folder / "data").iterdir() if p.name not in spec.get("originals", []))
    plan_path = folder / "plan.json"
    if spec.get("plan"):
        plan = json.loads(plan_path.read_text("utf-8-sig"))
        plan.update(spec["plan"])
        plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=1), "utf-8")
    out = folder / "out"
    args = ["--request", request, "--plan", plan_path, "--out", out, "--data", *data]
    if spec.get("originals"):
        args += ["--originals", *[folder / "data" / n for n in spec["originals"]]]
    identity = folder / "identity.json"
    if identity.is_file():
        if (folder / "logo.svg").is_file():
            profile = json.loads(identity.read_text("utf-8"))
            profile["logo"] = {"path": "logo.svg", "alt": profile["organization"]["name"]}
            identity.write_text(json.dumps(profile, ensure_ascii=False, indent=1), "utf-8")
        args += ["--identity", identity]
    if spec.get("style"):
        args += ["--chart-style", spec["style"]]
    return args, out


def publish(source: Path, name: str, width: int = WIDTH) -> str:
    """Resize and compress one rendered page: JPEG for pages with imagery, 64-colour PNG for the rest."""
    image = Image.open(source).convert("RGB")
    image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
    data = io.BytesIO()
    if name in FULL_COLOUR:
        suffix = "jpg"
        image.save(data, "JPEG", quality=86, optimize=True, progressive=True)
    else:
        suffix = "png"
        image.quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(data, "PNG", optimize=True)
    target = OUT / f"{name}.{suffix}"
    for other in (OUT / f"{name}.png", OUT / f"{name}.jpg"):
        other.unlink(missing_ok=True)
    target.write_bytes(data.getvalue())
    return target.name


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", help="work folder (kept); by default a temporary one")
    parser.add_argument("--only", nargs="+", choices=sorted(CASES))
    args = parser.parse_args(argv)
    work = Path(args.work).resolve() if args.work else Path(tempfile.mkdtemp(prefix="cer-gallery-"))
    work.mkdir(parents=True, exist_ok=True)
    run([ROOT / "packaging" / "build_package.py", "--out", work / "package"])
    package = work / "package" / "corporate-editorial-reports"
    cer = package / "scripts" / "cer.py"
    catalog = make_art(cer, work)
    selection = json.loads((HERE / "selection.json").read_text("utf-8")) if (HERE / "selection.json").is_file() else {}
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for name, spec in CASES.items():
        if args.only and name not in args.only:
            continue
        command, out = prepare(name, spec, package, work)
        if spec.get("photos"):
            command += ["--photos", catalog]
        done = run([cer, "report", *command], ok=(0, 1))
        report = json.loads((out / "acceptance-report.json").read_text("utf-8"))
        run([cer, "preview", out])
        summary[name] = {"status": report["status"], "exit": done.returncode, "pages": report.get("total_pages"),
                         "fail": [c["id"] for c in report.get("checks", []) if c["result"] == "FAIL"]}
        for target, page in selection.get(name, {}).items():
            publish(out / "preview" / f"p{page:02d}.png", target)
        print(name, json.dumps(summary[name], ensure_ascii=False))
    print("work folder:", work)
    return 0 if all(not v["fail"] for v in summary.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
