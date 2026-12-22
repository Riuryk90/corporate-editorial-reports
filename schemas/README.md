# schemas

**[PROPUESTO]** Estructura conceptual con un primer esquema preliminar (FUNC-02). Todo lo demás en esta carpeta sigue **[NO IMPLEMENTADO]**.

| Archivo | Estado | Contenido |
|---|---|---|
| `report-input.schema.json` | **[PROPUESTO]** v0.1, preliminar | Descripción verificable del contrato de entrada `report-input`: independiente del motor PDF, con cuatro campos de primer nivel obligatorios (`schema_version`, `report`, `request`, `sources`) más el idioma, que tiene valor por defecto `es`. Borrador JSON Schema 2020-12. |
| `report-input-v0.2.schema.json` | v0.2 (CONTRACT-02): diseño **[APROBADO]** por el propietario; implementación preliminar | Extensión aditiva y opcional de v0.1: `derivations[].result_data_id` y `sources[].date_kind`. Generado por `validate_input.schema_text("0.2")`; una prueba comprueba que coincide. v0.1 no cambia. |

| `corporate-identity-v0.1.schema.json` | **ID-01 [EXPERIMENTAL]** v0.1, preliminar | Perfil de identidad corporativa (independiente de `report-input`): `organization`, `logo`, `colors`, `typography`, `brand`, `contrast_policy`, `metadata`; sin claves desconocidas. Generado por `tools/identity.py --print-schema`; la ruta y el contenido del logotipo, el contraste y la disponibilidad tipográfica los comprueba solo el validador. |

- El esquema **se genera** desde la especificación declarativa de `tools/validate_input.py`; una prueba automática comprueba que el archivo coincide con lo que genera el validador. Para regenerarlo: `python tools/validate_input.py --print-schema` (solo escribe en la salida estándar).
- **No depende de `jsonschema` ni de paquetes externos.** El validador del repositorio no lo interpreta con una biblioteca: aplica las mismas reglas en Python estándar. El identificador `$schema` no se descarga.
- Qué comprueba el esquema y qué comprueba solo el validador: ver [`docs/CONTRACT.md`](../docs/CONTRACT.md) y las claves `x-checked-by-schema` / `x-checked-only-by-validator` del propio archivo.
- Cada campo lleva `x-agent-policy` (`user`, `infer`, `propose`, `confirm`): qué puede completar el agente y qué exige confirmación humana.
- Un documento estructuralmente válido **no** equivale a un informe aprobado ni a fuentes fiables.

Las versiones del contrato son preliminares y pueden cambiar sin compatibilidad hacia atrás hasta que el propietario las apruebe. No añadir implementaciones funcionales definitivas sin autorización del propietario.
