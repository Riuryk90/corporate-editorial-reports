/* Industry templates: starting points that only preselect options of the wizard. Strict JSON inside an assignment. */
window.CER_TEMPLATES = [
  { "id": "management", "industry": "management", "audience": "board", "pages": "8", "analytics": ["quality", "comparison", "findings"], "structure": ["cover", "summary", "contents", "recommendations", "back"],
    "comments": { "en": "What improved, what worsened and what should be decided?", "es": "¿Qué mejoró, qué empeoró y qué conviene decidir?" } },
  { "id": "finance", "industry": "finance", "audience": "board", "pages": "10", "analytics": ["quality", "comparison", "findings", "decomposition"], "structure": ["cover", "summary", "contents", "recommendations", "back"],
    "comments": { "en": "Where did we gain or lose ground, and what explains the change in the total?", "es": "¿Dónde ganamos o perdimos terreno y de qué está hecho el cambio del total?" } },
  { "id": "property", "industry": "property", "audience": "committee", "pages": "6", "analytics": ["quality", "comparison", "findings"], "structure": ["cover", "summary", "recommendations", "back"],
    "comments": { "en": "Which expense categories explain the change and what should be checked? No personal data.", "es": "¿Qué partidas concentran el cambio y qué conviene verificar? Sin datos personales." } },
  { "id": "technology", "industry": "technology", "audience": "technical", "pages": "6", "analytics": ["quality", "comparison", "series", "anomalies"], "structure": ["cover", "summary", "contents", "recommendations"],
    "comments": { "en": "Availability, incidents and resolution time: what changed and what still needs proof?", "es": "Disponibilidad, incidentes y tiempo de resolución: ¿qué cambió y qué falta demostrar?" } },
  { "id": "logistics", "industry": "logistics", "audience": "board", "pages": "6", "analytics": ["quality", "comparison", "findings", "decomposition"], "structure": ["cover", "summary", "recommendations", "back"],
    "comments": { "en": "Why did cost rise, how is punctuality and is the fleet paying off?", "es": "¿Por qué subió el costo, cómo va la puntualidad y si la flota rinde?" } },
  { "id": "retail", "industry": "retail", "audience": "board", "pages": "8", "analytics": ["comparison", "findings", "decomposition", "distribution"], "structure": ["cover", "summary", "contents", "recommendations", "back"],
    "comments": { "en": "Which stores grew through more sales and which through a higher ticket?", "es": "¿Qué locales crecieron por más ventas y cuáles por un ticket mayor?" } },
  { "id": "hr", "industry": "hr", "audience": "board", "pages": "6", "analytics": ["quality", "comparison", "findings"], "structure": ["cover", "summary", "recommendations", "back"],
    "comments": { "en": "Headcount, turnover, training and accidents, aggregated only.", "es": "Dotación, rotación, capacitación y accidentes, solo agregados." } },
  { "id": "education", "industry": "education", "audience": "public", "pages": "5", "analytics": ["comparison", "findings"], "structure": ["cover", "summary", "contents", "recommendations"],
    "comments": { "en": "Why did withdrawals change and what should we focus on? Causes only as hypotheses.", "es": "¿Por qué cambiaron los retiros y en qué concentrarnos? Las causas solo como hipótesis." } },
  { "id": "projects", "industry": "projects", "audience": "board", "pages": "6", "analytics": ["quality", "comparison", "findings"], "structure": ["cover", "summary", "recommendations"],
    "comments": { "en": "Planned against actual progress and spending; what is missing to explain the gaps?", "es": "Avance y gasto planificados frente a reales; ¿qué falta para explicar las brechas?" } },
  { "id": "sustainability", "industry": "sustainability", "audience": "board", "pages": "6", "analytics": ["quality", "comparison", "findings"], "structure": ["cover", "summary", "contents", "recommendations", "back"],
    "comments": { "en": "Are we producing more cleanly per unit? State what the environmental scope leaves out.", "es": "¿Producimos más limpio por unidad? Diga qué deja fuera el alcance ambiental." } }
];
