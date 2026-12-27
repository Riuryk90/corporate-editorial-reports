"""Inspección mínima, de solo lectura, de PDF generados por Edge/Chromium (FUNC-05.2).

**[PROPUESTO] · preliminar.** Biblioteca estándar únicamente (`re`, `zlib`, `hashlib`).
Reconoce el subconjunto de PDF que produce Skia/Chromium (PDF 1.4, sin flujos de
objetos ni cifrado, fuentes Type0 con `/ToUnicode`). **No** es un lector de PDF
general: ante algo fuera de ese subconjunto lanza `PdfInspectError` en lugar de
adivinar. No valida PDF/UA ni PDF/A y no verifica firmas.

Devuelve hechos medidos (tamaño de página, texto con posición, fuentes,
metadatos); los criterios de aceptación viven en `pdf_build.py`.
"""

from __future__ import annotations

import hashlib
import math
import re
import zlib

SUBSET_RE = re.compile(rb"^[A-Z]{6}\+")


class PdfInspectError(Exception):
    pass


# --------------------------------------------------------------------- objetos
def _parse_objects(data: bytes) -> dict[int, tuple[bytes, bytes | None]]:
    """número de objeto → (cuerpo del diccionario/valor, datos del flujo ya sin filtrar o None)."""
    if not data.startswith(b"%PDF-"):
        raise PdfInspectError("no es un PDF (falta la cabecera)")
    objs: dict[int, tuple[bytes, bytes | None]] = {}
    pos = 0
    head = re.compile(rb"(?<![0-9])(\d+) 0 obj\b")
    while True:
        m = head.search(data, pos)
        if not m:
            break
        num, start = int(m.group(1)), m.end()
        s = data.find(b"stream", start)
        e = data.find(b"endobj", start)
        if e < 0:
            raise PdfInspectError(f"objeto {num} sin endobj")
        if 0 <= s < e and re.match(rb"stream\r?\n", data[s:s + 8]):
            dict_part = data[start:s]
            ln = re.search(rb"/Length\s+(\d+)(?!\s+\d+\s+R)", dict_part)
            body_start = s + (8 if data[s:s + 8].startswith(b"stream\r\n") else 7)
            if ln:
                raw = data[body_start:body_start + int(ln.group(1))]
                end = body_start + int(ln.group(1))
            else:
                end = data.find(b"endstream", body_start)
                raw = data[body_start:end].rstrip(b"\r\n")
            if b"/FlateDecode" in dict_part:
                try:
                    raw = zlib.decompress(raw)
                except zlib.error as exc:
                    raise PdfInspectError(f"objeto {num}: flujo Flate dañado") from exc
            elif re.search(rb"/Filter\s*(\[|/)", dict_part) and not re.search(rb"/Filter\s*/DCTDecode\b", dict_part):
                raw = None  # filtro no soportado: no se usa (un JPEG se conserva tal cual para identificarlo por contenido)
            objs[num] = (dict_part, raw)
            pos = data.find(b"endobj", end) + 6
        else:
            objs[num] = (data[start:e], None)
            pos = e + 6
    if not objs:
        raise PdfInspectError("PDF sin objetos")
    if b"/ObjStm" in data:
        raise PdfInspectError("flujos de objetos (/ObjStm) no soportados")
    if b"/Encrypt" in data:
        raise PdfInspectError("PDF cifrado no soportado")
    return objs


def _ref(body: bytes, key: bytes) -> int | None:
    m = re.search(rb"/" + key + rb"\s+(\d+) 0 R", body)
    return int(m.group(1)) if m else None


def _num_list(body: bytes, key: bytes) -> list[float] | None:
    m = re.search(rb"/" + key + rb"\s*\[([^\]]*)\]", body)
    if not m:
        return None
    try:
        return [float(x) for x in m.group(1).split()]
    except ValueError:  # p. ej. `[0 0 abc 842]`: se trata como «sin MediaBox válida», no como defecto interno
        return None


def _kids(body: bytes) -> list[int]:
    m = re.search(rb"/Kids\s*\[([^\]]*)\]", body)
    return [int(x) for x in re.findall(rb"(\d+) 0 R", m.group(1))] if m else []


def _literal(body: bytes, key: bytes) -> str | None:
    h = re.search(rb"/" + key + rb"\s*<([0-9A-Fa-f\s]*)>", body)
    if h:
        raw = bytes.fromhex(re.sub(rb"\s", b"", h.group(1)).decode())
        return raw[2:].decode("utf-16-be", "replace") if raw.startswith(b"\xfe\xff") else raw.decode("latin-1")
    m = re.search(rb"/" + key + rb"\s*\(((?:[^()\\]|\\.)*)\)", body)
    if not m:
        return None
    raw = m.group(1)
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", "replace")
    return raw.decode("latin-1")


# --------------------------------------------------------------------- fuentes
def _tounicode(stream: bytes | None) -> dict[int, str]:
    if not stream:
        return {}
    text = stream.decode("latin-1")
    out: dict[int, str] = {}

    def u16(h: str) -> str:
        return bytes.fromhex(h).decode("utf-16-be", "replace")

    for block in re.findall(r"beginbfchar(.*?)endbfchar", text, re.S):
        for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            out[int(src, 16)] = u16(dst)
    for block in re.findall(r"beginbfrange(.*?)endbfrange", text, re.S):
        for lo, hi, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
            base = u16(dst)
            for i in range(int(lo, 16), int(hi, 16) + 1):
                out[i] = base[:-1] + chr(ord(base[-1]) + i - int(lo, 16))
    return out


def _font_info(objs, num: int) -> dict:
    body, _ = objs[num]
    base = re.search(rb"/BaseFont\s*/([^\s/\[\]<>()]+)", body)
    info = {
        "object": num,
        "base_font": base.group(1).decode("latin-1") if base else None,
        "subtype": (re.search(rb"/Subtype\s*/(\w+)", body) or [None, b""])[1].decode(),
        "subset": bool(base and SUBSET_RE.match(base.group(1))),
        "embedded": False,
        "to_unicode": {},
    }
    desc_obj = _ref(body, b"FontDescriptor")
    dfs = re.search(rb"/DescendantFonts\s*\[\s*(\d+) 0 R", body)
    if dfs:
        dbody, _ = objs[int(dfs.group(1))]
        desc_obj = _ref(dbody, b"FontDescriptor")
    if desc_obj is not None and desc_obj in objs:
        fd = objs[desc_obj][0]
        info["embedded"] = any(_ref(fd, k) is not None for k in (b"FontFile", b"FontFile2", b"FontFile3"))
    tu = _ref(body, b"ToUnicode")
    if tu is not None and tu in objs:
        info["to_unicode"] = _tounicode(objs[tu][1])
    return info


# ------------------------------------------------------------------ contenido
_TOK = re.compile(rb"<[0-9A-Fa-f\s]*>|\((?:[^()\\]|\\.)*\)|\[|\]|/[^\s/\[\]<>()]+|[-+]?\d*\.?\d+|[A-Za-z'\"*]+")


def _mul(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


def _decode(hexstr: bytes, tu: dict[int, str]) -> str:
    h = re.sub(rb"[<>\s]", b"", hexstr).decode()
    if len(h) % 4:
        h += "0" * (4 - len(h) % 4)
    return "".join(tu.get(int(h[i:i + 4], 16), "\ufffd") for i in range(0, len(h), 4))


def _runs(content: bytes, fonts: dict[str, dict], height: float) -> list[dict]:
    """Tramos de texto con posición de la línea base (pt, origen arriba-izquierda)."""
    stack: list[tuple] = []
    ctm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    tm = lm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    font, size = None, 0.0
    runs: list[dict] = []
    cur: dict | None = None
    operands: list = []
    in_array: list | None = None

    def emit(text: str):
        nonlocal cur
        if cur is None:
            dev = _mul(lm, ctm)
            scale = math.hypot(ctm[2], ctm[3]) * math.hypot(lm[2], lm[3])
            cur = {"x": round(dev[4], 3), "y": round(height - dev[5], 3),
                   "size": round(size * scale, 3), "font": font["base_font"] if font else None, "text": ""}
            runs.append(cur)
        cur["text"] += text

    for m in _TOK.finditer(content):
        t = m.group(0)
        if t == b"[":
            in_array = []
            continue
        if t == b"]":
            operands.append(in_array)
            in_array = None
            continue
        is_operand = t[:1] in (b"<", b"(", b"/") or re.fullmatch(rb"[-+]?\d*\.?\d+", t)
        if is_operand:
            val = t if not re.fullmatch(rb"[-+]?\d*\.?\d+", t) else float(t)
            (in_array if in_array is not None else operands).append(val)
            continue
        op = t.decode("latin-1")
        try:
            if op == "q":
                stack.append(ctm)
            elif op == "Q":
                ctm = stack.pop() if stack else ctm
            elif op == "cm" and len(operands) >= 6:
                ctm = _mul(tuple(operands[-6:]), ctm)
            elif op == "BT":
                tm = lm = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
                cur = None
            elif op == "Tf" and len(operands) >= 2:
                font = fonts.get(operands[-2].decode()[1:])
                size = float(operands[-1])
                cur = None
            elif op == "Tm" and len(operands) >= 6:
                tm = lm = tuple(operands[-6:])
                cur = None
            elif op in ("Td", "TD") and len(operands) >= 2:
                lm = _mul((1.0, 0.0, 0.0, 1.0, operands[-2], operands[-1]), lm)
                tm = lm
            elif op == "Tj" and operands and isinstance(operands[-1], bytes) and font:
                emit(_decode(operands[-1], font["to_unicode"]))
            elif op == "TJ" and operands and isinstance(operands[-1], list) and font:
                for item in operands[-1]:
                    if isinstance(item, bytes):
                        emit(_decode(item, font["to_unicode"]))
        except (IndexError, ValueError, KeyError) as exc:
            raise PdfInspectError(f"contenido no interpretable ({op})") from exc
        operands = []
    return runs


# ------------------------------------------------------------------ documento
def _page_order(objs) -> tuple:
    """(número del catálogo, números de las páginas en orden)."""
    cat = next((n for n, (b, _) in objs.items() if re.search(rb"/Type\s*/Catalog", b)), None)
    if cat is None:
        raise PdfInspectError("sin catálogo")
    root = _ref(objs[cat][0], b"Pages")
    if root is None:
        raise PdfInspectError("catálogo sin árbol de páginas")
    order: list[int] = []
    seen: set[int] = set()

    def walk(n: int):
        if n not in objs:
            raise PdfInspectError(f"el árbol de páginas apunta al objeto inexistente {n}")
        if n in seen:
            raise PdfInspectError("árbol de páginas cíclico")
        seen.add(n)
        body = objs[n][0]
        if re.search(rb"/Type\s*/Pages\b", body):
            for k in _kids(body):
                walk(k)
        else:
            order.append(n)

    walk(root)
    return cat, order


def _resources(objs, body: bytes) -> bytes:
    ref = re.search(rb"/Resources\s+(\d+) 0 R", body)
    return objs[int(ref[1])][0] if ref and int(ref[1]) in objs else body


def _draws(objs, content: bytes, resources: bytes, ctm: tuple, out: list, depth: int = 0) -> None:
    """Imágenes que un flujo de contenido dibuja de verdad (operador `Do`), entrando en los formularios que use."""
    table = re.search(rb"/XObject\s*<<([^<>]*)>>", resources)
    names = {name: int(num) for name, num in re.findall(rb"/([^\s/<>]+)\s+(\d+) 0 R", table[1] if table else b"")}
    stack, operands = [], []
    for m in _TOK.finditer(content):
        t = m.group(0)
        if t[:1] in (b"<", b"(", b"/", b"[", b"]") or re.fullmatch(rb"[-+]?\d*\.?\d+", t):
            operands.append(t)
            continue
        if t == b"q":
            stack.append(ctm)
        elif t == b"Q":
            ctm = stack.pop() if stack else ctm
        elif t == b"cm" and len(operands) >= 6:
            ctm = _mul(tuple(float(x) for x in operands[-6:]), ctm)
        elif t == b"Do" and operands:
            body, stream = objs.get(names.get(operands[-1][1:]), (b"", None))
            if re.search(rb"/Subtype\s*/Image\b", body):
                size = [re.search(rb"/" + k + rb"\s+(\d+)", body) for k in (b"Width", b"Height")]
                if all(size) and stream is not None:
                    out.append({"width": int(size[0][1]), "height": int(size[1][1]),
                                "sha256": hashlib.sha256(stream).hexdigest(), "jpeg": b"/DCTDecode" in body,
                                "draw_w_pt": math.hypot(ctm[0], ctm[1]), "draw_h_pt": math.hypot(ctm[2], ctm[3])})
            elif re.search(rb"/Subtype\s*/Form\b", body) and stream is not None and depth < 8:
                matrix = _num_list(body, b"Matrix")
                _draws(objs, stream, _resources(objs, body), _mul(tuple(matrix), ctm) if matrix else ctm, out, depth + 1)
        operands = []


def page_images(data: bytes) -> list:
    """Por página, cada imagen dibujada: píxeles, huella del flujo almacenado (los bytes del JPEG, o los píxeles ya
    descomprimidos) y tamaño de dibujo en puntos. Una imagen reutilizada figura en cada página que la dibuja."""
    objs = _parse_objects(data)
    pages = []
    for number in _page_order(objs)[1]:
        body = objs[number][0]
        content = objs.get(_ref(body, b"Contents"), (b"", b""))[1] or b""
        found: list = []
        try:
            _draws(objs, content, _resources(objs, body), (1.0, 0.0, 0.0, 1.0, 0.0, 0.0), found)
        except (ValueError, IndexError) as exc:
            raise PdfInspectError("contenido no interpretable (imágenes)") from exc
        pages.append(found)
    return pages


def inspect_pdf(data: bytes) -> dict:
    """Hechos medidos de un PDF de Chromium. Lanza `PdfInspectError` si no se puede leer."""
    objs = _parse_objects(data)
    cat, order = _page_order(objs)
    info_obj = re.search(rb"/Info\s+(\d+) 0 R", data[data.rfind(b"trailer"):] if b"trailer" in data else data)
    info_body = objs[int(info_obj.group(1))][0] if info_obj and int(info_obj.group(1)) in objs else b""
    pages = []
    all_fonts: dict[str, dict] = {}
    fingerprint = hashlib.sha256()
    for idx, pnum in enumerate(order, 1):
        body = objs[pnum][0]
        box = _num_list(body, b"MediaBox")
        if not box or len(box) != 4:
            raise PdfInspectError(f"página {idx} sin MediaBox")
        w, h = box[2] - box[0], box[3] - box[1]
        rot = re.search(rb"/Rotate\s+(-?\d+)", body)
        fonts: dict[str, dict] = {}
        fm = re.search(rb"/Font\s*<<(.*?)>>", body, re.S)
        for name, fnum in re.findall(rb"/(\w+)\s+(\d+) 0 R", fm.group(1) if fm else b""):
            fi = _font_info(objs, int(fnum))
            fonts[name.decode()] = fi
            all_fonts[fi["base_font"] or name.decode()] = {k: v for k, v in fi.items() if k != "to_unicode"}
        cnum = _ref(body, b"Contents")
        content = objs[cnum][1] if cnum in objs and objs[cnum][1] is not None else b""
        fingerprint.update(content)
        annots = re.findall(rb"(\d+) 0 R", (re.search(rb"/Annots\s*\[([^\]]*)\]", body) or [0, b""])[1])
        uris = sum(1 for a in annots if int(a) in objs and b"/URI" in objs[int(a)][0])
        pages.append({
            "index": idx, "width_pt": round(w, 5), "height_pt": round(h, 5),
            "rotate": int(rot.group(1)) if rot else 0,
            "runs": _runs(content, fonts, h), "annotations": len(annots), "uri_annotations": uris,
        })
    return {
        "page_count": len(pages),
        "pages": pages,
        "fonts": sorted(all_fonts.values(), key=lambda f: f["base_font"] or ""),
        "lang": _literal(objs[cat][0], b"Lang"),
        "tagged": b"/StructTreeRoot" in objs[cat][0] and b"/Marked true" in objs[cat][0],
        "title": _literal(info_body, b"Title"),
        "producer": _literal(info_body, b"Producer"),
        "content_fingerprint": fingerprint.hexdigest(),
    }


def page_text(page: dict) -> str:
    """Texto de una página, en orden de dibujo, con un espacio entre tramos."""
    return " ".join(r["text"] for r in page["runs"])
