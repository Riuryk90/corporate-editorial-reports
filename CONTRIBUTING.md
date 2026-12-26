# Contribuir

**Community 1.0.0 todavía no acepta contribuciones externas de código.** Antes de aceptarlas, el propietario debe definir la política (CLA o DCO, estilo y revisión). **[PENDIENTE]**

## Avisar de un defecto

Cuando el repositorio sea público y el propietario habilite los *issues*, úselos con: versión, sistema operativo, qué pidió, qué esperaba y qué obtuvo. Use **datos sintéticos**: nunca adjunte cifras reales, informes de su organización ni archivos de decisiones con datos propios. Para vulnerabilidades, siga [SECURITY.md](SECURITY.md).

## Reglas para quien desarrolla

1. Leer `AGENTS.md` y `DECISIONS.md` antes de actuar.
2. Commits, `push`, cambios de remoto y reescritura de historial requieren autorización explícita del propietario. Autor de los commits: `Riuryk90`, con su correo `noreply` de GitHub. Sin *trailers* `Co-Authored-By`.
3. Sin dependencias nuevas, binarios ni datos confidenciales. Solo datos sintéticos, rotulados como ficticios.
4. Verificación:

```powershell
python -X dev -W error -m unittest discover -s tests
```

```powershell
python -X utf8 docs/checks/check_docs.py
```

```powershell
python -X utf8 docs/checks/test_wizard.py
```

5. Registrar resultados como PASS / FAIL / BLOCKED / NOT TESTED / N/A, con evidencia. No declarar compatibilidad que no se haya probado.
