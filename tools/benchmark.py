#!/usr/bin/env python3
"""Componente de benchmark ejecutivo (M3, **[EXPERIMENTAL]**; sin commit). Solo biblioteca estándar.

Regla inicial SEM-08 (DEC-01): **los comparadores se declaran**; la selección automática definitiva es una función
futura. Este módulo lee un archivo **independiente** `benchmark-config` v0.1 (opción `--benchmark` de `report_build.py`,
solo estilo `candidate-c`; no amplía `report-input`), evalúa el universo declarado y produce un resultado auditable:

- roles: `entity` (la entidad del informe), `next_superior` (comparable inmediatamente mejor ubicado), `next_inferior`
  (comparable inmediatamente peor ubicado) y `leader` (primer lugar del universo comparable);
- ordenación por valor (descendente si la polaridad es `higher_is_better` o no está declarada; ascendente si
  `lower_is_better`). Sin polaridad declarada el orden es **por valor, no un juicio de calidad** y no se habla de «líder»;
- compatibilidad: misma unidad, mismo período y misma metodología que el indicador; lo que no cumple se **excluye con
  causa**, pero permanece visible (el universo completo se conserva);
- duplicados (mismo `id`: error; mismo nombre: advertencia), empates (un vecino empatado es **ambiguo**: nunca se elige
  uno en silencio), entidad primera o última (rol «no aplica»), universo insuficiente, datos ausentes;
- los roles se toman de lo **declarado** (`roles`); si no hay declaración se calcula una *propuesta* que se muestra
  como tal y no se presenta como comparador elegido; un comparador declarado que no es el vecino inmediato se admite
  con advertencia (se muestra el declarado y se indica el vecino calculado).

Los valores del benchmark son **datos declarados en el archivo de configuración**, no verificados, y no pasan por la
cadena de evidencia FUNC-02/03/04; así se rotulan. Nada se envía a servicios externos.
"""

from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation

BENCHMARK_VERSION = "0.1"
CONFIG_SCHEMA = "benchmark-config-0.1"
STATUS = "experimental"
MIN_COMPARABLE = 3            # entidad + al menos dos comparables
MAX_ENTRIES = 60
ROLES = ("next_superior", "next_inferior", "leader")
POLARITIES = (None, "higher_is_better", "lower_is_better")
MAX_CONFIG_BYTES = 1_000_000


class BenchmarkError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.message = code, message


REASON_TEXT = {"INCOMPATIBLE_UNIT": "unidad distinta", "INCOMPATIBLE_PERIOD": "período distinto", "INCOMPATIBLE_METHODOLOGY": "metodología distinta",
               "METHODOLOGY_NOT_DECLARED": "metodología no declarada", "MISSING_VALUE": "sin dato"}


def _dec(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def _f(code, severity, message, **extra):
    d = {"code": code, "severity": severity, "message": message}
    d.update(extra)
    return d


def _text(x):
    return " ".join(str(x).split()) if x is not None else ""


def load_config(path: str, *, source_ids=None) -> list:
    """Carga el archivo y devuelve una lista de resultados evaluados (uno por benchmark). Errores estructurales →
    `BenchmarkError`; el resto son hallazgos dentro de cada resultado."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_CONFIG_BYTES + 1)
        if len(raw) > MAX_CONFIG_BYTES:
            raise BenchmarkError("BMK-SIZE", "el archivo de benchmark es demasiado grande.")
        cfg = json.loads(raw.decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        if isinstance(exc, BenchmarkError):
            raise
        raise BenchmarkError("BMK-JSON", f"no se puede leer el archivo de benchmark: {exc}")
    return evaluate_config(cfg, source_ids=source_ids)


def evaluate_config(cfg, *, source_ids=None) -> list:
    if not isinstance(cfg, dict) or cfg.get("schema_version") != CONFIG_SCHEMA or not isinstance(cfg.get("benchmarks"), list):
        raise BenchmarkError("BMK-SCHEMA", f"se espera un objeto con schema_version «{CONFIG_SCHEMA}» y una lista `benchmarks`.")
    seen, out = set(), []
    for b in cfg["benchmarks"]:
        res = evaluate(b, source_ids=source_ids)
        if res["id"] in seen:
            raise BenchmarkError("BMK-SCHEMA", f"identificador de benchmark repetido: {res['id']}")
        seen.add(res["id"])
        out.append(res)
    return out


def evaluate(b: dict, *, source_ids=None) -> dict:
    if not isinstance(b, dict) or not b.get("id") or not isinstance(b.get("metric"), dict) or not isinstance(b.get("universe"), list):
        raise BenchmarkError("BMK-SCHEMA", "cada benchmark necesita `id`, `metric` y `universe`.")
    if len(b["universe"]) > MAX_ENTRIES:
        raise BenchmarkError("BMK-SIZE", f"el universo supera {MAX_ENTRIES} entradas.")
    m = b["metric"]
    polarity = m.get("polarity")
    if polarity not in POLARITIES:
        raise BenchmarkError("BMK-SCHEMA", f"{b['id']}: polaridad no admitida «{polarity}».")
    metric = {"label": _text(m.get("label")), "unit": _text(m.get("unit")), "period": _text(m.get("period")),
              "methodology": _text(m.get("methodology")), "polarity": polarity}
    if not metric["label"] or not metric["unit"] or not metric["period"]:
        raise BenchmarkError("BMK-SCHEMA", f"{b['id']}: el indicador requiere `label`, `unit` y `period`.")
    findings, entries, ids = [], [], set()
    for e in b["universe"]:
        if not isinstance(e, dict) or not e.get("id"):
            raise BenchmarkError("BMK-SCHEMA", f"{b['id']}: toda entrada del universo requiere `id`.")
        if e["id"] in ids:
            findings.append(_f("BMK-DUP-ID", "ERROR", f"identificador repetido en el universo: {e['id']}.", entry=e["id"]))
            continue
        ids.add(e["id"])
        entries.append({"id": str(e["id"]), "name": _text(e.get("name")) or str(e["id"]), "value": e.get("value"),
                        "unit": _text(e.get("unit")), "period": _text(e.get("period")), "methodology": _text(e.get("methodology")),
                        "source_id": e.get("source_id"), "status": "comparable", "reasons": [], "rank": None, "tie_with": []})
    names = {}
    for e in entries:
        names.setdefault(e["name"].lower(), []).append(e["id"])
    for n, group in names.items():
        if len(group) > 1:
            findings.append(_f("BMK-DUP-NAME", "WARNING", f"el mismo nombre figura con varios identificadores: {', '.join(group)}.", entries=group))
    entity_id = b.get("entity")
    by_id = {e["id"]: e for e in entries}
    if entity_id not in by_id:
        findings.append(_f("BMK-NO-ENTITY", "ERROR", f"la entidad «{entity_id}» no está en el universo declarado."))
    for e in entries:
        v = _dec(e["value"])
        if v is None:
            e["status"], e["reasons"] = "excluded", ["MISSING_VALUE"]
            continue
        e["_v"] = v
        if e["unit"] != metric["unit"]:
            e["reasons"].append("INCOMPATIBLE_UNIT")
        if e["period"] != metric["period"]:
            e["reasons"].append("INCOMPATIBLE_PERIOD")
        if metric["methodology"] and e["methodology"] != metric["methodology"]:
            e["reasons"].append("INCOMPATIBLE_METHODOLOGY" if e["methodology"] else "METHODOLOGY_NOT_DECLARED")
        if e["reasons"]:
            e["status"] = "excluded"
        if e["source_id"] is not None and source_ids is not None and e["source_id"] not in source_ids:
            findings.append(_f("BMK-SOURCE", "ERROR", f"{e['id']}: source_id «{e['source_id']}» no existe en el informe.", entry=e["id"]))
        if e["source_id"] is None:
            findings.append(_f("BMK-NO-SOURCE", "WARNING", f"{e['id']}: sin fuente enlazada; dato solo declarado.", entry=e["id"]))
    if entity_id in by_id and by_id[entity_id]["status"] != "comparable":
        findings.append(_f("BMK-ENTITY-NOT-COMPARABLE", "ERROR",
                           f"la entidad no es comparable consigo misma en este indicador: {', '.join(by_id[entity_id]['reasons'])}."))
    comp = [e for e in entries if e["status"] == "comparable"]
    comp.sort(key=lambda e: (e["_v"] if polarity == "lower_is_better" else e["_v"].copy_negate(), e["id"]))
    # posiciones con empates: «1, 2, 2, 4»
    rank = 0
    for i, e in enumerate(comp):
        if i == 0 or e["_v"] != comp[i - 1]["_v"]:
            rank = i + 1
        e["rank"] = rank
    for e in comp:
        e["tie_with"] = [o["id"] for o in comp if o is not e and o["_v"] == e["_v"]]
    for e in entries:
        if e["status"] == "excluded":
            findings.append(_f("BMK-EXCLUDED", "WARNING",
                               f"{e['name']} ({e['id']}): excluida del ranking ({', '.join(REASON_TEXT[x] for x in e['reasons'])}); sigue visible en el universo.", entry=e["id"]))
    if len(comp) < MIN_COMPARABLE:
        findings.append(_f("BMK-INSUFFICIENT", "WARNING",
                           f"universo comparable insuficiente ({len(comp)}; se requieren al menos {MIN_COMPARABLE}): no se calculan posiciones relativas."))
    declared = b.get("roles") or {}
    if not isinstance(declared, dict) or any(k not in ROLES for k in declared):
        raise BenchmarkError("BMK-SCHEMA", f"{b['id']}: `roles` admite solo {', '.join(ROLES)}.")
    roles, ent = {}, by_id.get(entity_id)
    ent_ok = ent is not None and ent["status"] == "comparable" and len(comp) >= MIN_COMPARABLE
    computed = _neighbours(comp, ent) if ent_ok else {r: {"status": "NOT_COMPUTED"} for r in ROLES}
    for r in ROLES:
        c = computed[r]
        if r in declared and declared[r] is not None:
            did = declared[r]
            d = by_id.get(did)
            if d is None:
                findings.append(_f("BMK-ROLE-UNKNOWN", "ERROR", f"rol {r}: «{did}» no está en el universo.", role=r))
                roles[r] = {"status": "ERROR", "id": did, "origin": "declared"}
            elif d["status"] != "comparable":
                findings.append(_f("BMK-ROLE-NOT-COMPARABLE", "ERROR", f"rol {r}: «{did}» no es comparable ({', '.join(d['reasons'])}).", role=r))
                roles[r] = {"status": "ERROR", "id": did, "origin": "declared"}
            else:
                roles[r] = {"status": "DECLARED", "id": did, "origin": "declared"}
                if r != "leader" and did == entity_id:
                    findings.append(_f("BMK-ROLE-IS-ENTITY", "ERROR", f"rol {r}: la entidad no puede ser su propio comparable.", role=r))
                    roles[r]["status"] = "ERROR"
                elif c.get("status") == "COMPUTED" and did != c["id"]:
                    roles[r]["status"] = "DECLARED_NOT_ADJACENT"
                    roles[r]["computed_id"] = c["id"]
                    findings.append(_f("BMK-NOT-ADJACENT", "WARNING",
                                       f"rol {r}: se declaró «{did}» pero el vecino inmediato calculado es «{c['id']}»; se muestra el declarado.", role=r))
                elif c.get("status") == "AMBIGUOUS" and did not in c["candidates"]:
                    roles[r]["status"] = "DECLARED_NOT_ADJACENT"
                    roles[r]["computed_candidates"] = c["candidates"]
                    findings.append(_f("BMK-NOT-ADJACENT", "WARNING", f"rol {r}: «{did}» no figura entre los candidatos empatados {c['candidates']}.", role=r))
                elif c.get("status") == "NOT_APPLICABLE":
                    roles[r]["status"] = "DECLARED_NOT_ADJACENT"
                    findings.append(_f("BMK-NOT-ADJACENT", "WARNING", f"rol {r}: la entidad ocupa un extremo; el rol no aplica pero se declaró «{did}».", role=r))
        else:
            roles[r] = dict(c)
            roles[r]["origin"] = "proposal"
            if c.get("status") == "AMBIGUOUS":
                findings.append(_f("BMK-AMBIGUOUS", "WARNING",
                                   f"rol {r}: empate entre {', '.join(c['candidates'])}; no se elige uno automáticamente: se requiere declaración.", role=r))
            elif c.get("status") == "COMPUTED":
                findings.append(_f("BMK-PROPOSAL", "WARNING",
                                   f"rol {r}: no declarado; se muestra la propuesta «{c['id']}» (no es un comparador elegido).", role=r))
    sup, inf = (roles.get(r) or {} for r in ("next_superior", "next_inferior"))
    if sup.get("origin") == inf.get("origin") == "declared" and sup.get("id") == inf.get("id"):
        findings.append(_f("BMK-ROLE-REPEATED", "ERROR", f"«{sup['id']}» no puede ser a la vez comparable superior e inferior.",
                           role="next_inferior"))
    leader_tie = comp and len([e for e in comp if e["rank"] == 1]) > 1
    status = "OK"
    if any(f["severity"] == "ERROR" for f in findings):
        status = "ERROR"
    elif len(comp) < MIN_COMPARABLE:
        status = "INSUFFICIENT"
    elif any(roles[r].get("origin") == "proposal" and roles[r]["status"] in ("COMPUTED", "AMBIGUOUS") for r in ROLES):
        status = "NEEDS_DECISION"
    for e in entries:
        e.pop("_v", None)
    for e in entries:
        e["roles"] = [r for r in ROLES if roles.get(r, {}).get("id") == e["id"]] + (["entity"] if e["id"] == entity_id else [])
    return {"id": str(b["id"]), "title": _text(b.get("title")) or f"{metric['label']} frente a comparables", "after_section": b.get("after_section"),
            "metric": metric, "entity": entity_id, "entries": entries, "roles": roles, "status": status,
            "ordering": ("value_ascending" if polarity == "lower_is_better" else "value_descending"),
            "leader_label": "leader" if polarity else "highest_value",
            "leader_tie": bool(leader_tie), "comparable": len(comp), "excluded": len(entries) - len(comp), "findings": findings,
            "criteria": {"unit": metric["unit"], "period": metric["period"], "methodology": metric["methodology"] or None,
                         "selection": "comparadores declarados (SEM-08, alcance inicial)", "values": "declarados en la configuración de benchmark; no verificados"}}


def _neighbours(comp, ent):
    """Vecinos calculados del universo comparable ordenado (no decide nada: solo propone)."""
    out = {}
    better = [e for e in comp if e["rank"] < ent["rank"]]
    worse = [e for e in comp if e["rank"] > ent["rank"]]
    for role, group, pick in (("next_superior", better, max), ("next_inferior", worse, min)):
        if not group:
            out[role] = {"status": "NOT_APPLICABLE", "reason": "la entidad ocupa el primer lugar" if role == "next_superior" else "la entidad ocupa el último lugar"}
            continue
        r = pick(e["rank"] for e in group)
        near = [e["id"] for e in group if e["rank"] == r]
        out[role] = {"status": "COMPUTED", "id": near[0]} if len(near) == 1 else {"status": "AMBIGUOUS", "candidates": sorted(near)}
    top = [e["id"] for e in comp if e["rank"] == 1]
    out["leader"] = ({"status": "COMPUTED", "id": top[0]} if len(top) == 1 else {"status": "AMBIGUOUS", "candidates": sorted(top)}) if top else {"status": "NOT_COMPUTED"}
    if ent["rank"] == 1 and len(top) == 1:
        out["leader"] = {"status": "COMPUTED", "id": ent["id"], "note": "la entidad"}
    return out


def difference(entity_value, other_value):
    """(diferencia, porcentaje o None) de `other` frente a la entidad. Decimal exacto; sin redondeos."""
    a, b = _dec(entity_value), _dec(other_value)
    if a is None or b is None:
        return None, None
    d = b - a
    return d, (None if a == 0 else d / abs(a) * 100)


def summary(results) -> dict:
    return {"version": BENCHMARK_VERSION, "status": STATUS,
            "notice": "Valores y comparadores declarados en la configuración de benchmark; no verificados ni sometidos a FUNC-02/03/04.",
            "benchmarks": [{k: v for k, v in r.items()} for r in results]}


def has_errors(results) -> bool:
    return any(r["status"] == "ERROR" for r in results)


def augment(sem: dict, results: list) -> dict:
    """Copia del modelo semántico **solo para maquetar**, con una sección de benchmark por resultado. El modelo original y su
    huella (`semantic_sha256`) no cambian. La sección se inserta tras `after_section` o, por omisión, antes de las
    implicaciones/recomendaciones/metodología."""
    import copy
    out = copy.deepcopy(sem)
    existing = {s["id"] for s in out["sections"]}
    for r in results:
        sid = f"SEC-BM-{r['id']}"
        if sid in existing or any(b["id"] == f"BM-{r['id']}" for s in out["sections"] for b in s["blocks"]):
            raise BenchmarkError("BMK-ID", f"el identificador de benchmark «{r['id']}» choca con uno del informe.")
        sec = {"id": sid, "role": "benchmark",
               "blocks": [{"id": f"{sid}.heading.title", "type": "heading", "content": {"text": r["title"], "level": 2}, "priority": "essential"},
                          {"id": f"BM-{r['id']}", "type": "benchmark", "content": r, "evidence": [], "evidence_state": "PENDING",
                           "limitations": [], "priority": "essential"}]}
        idx = len(out["sections"])
        after = r.get("after_section")
        if after:
            pos = next((i for i, s in enumerate(out["sections"]) if s["id"] == after), None)
            if pos is None:
                raise BenchmarkError("BMK-AFTER", f"after_section «{after}» no existe en el informe.")
            idx = pos + 1
        else:
            for i, s in enumerate(out["sections"]):
                if s.get("role") in ("implications", "recommendations", "methodology", "sources_annexes"):
                    idx = i
                    break
        out["sections"].insert(idx, sec)
    return out
