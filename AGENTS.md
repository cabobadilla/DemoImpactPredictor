# AGENTS.md — Demo ImpactPredictor

## Objetivo

Construir una aplicación **Streamlit ejecutable y desatendida** que demuestre la
identificación completa y trazable del impacto de un cambio de diseño sobre una
base de documentos de ingeniería. La demo prueba que el impacto **se hereda, se
propaga entre especialidades y cruza contratos**, y que eso es detectable por un
motor de reglas + grafo aunque ninguna búsqueda textual lo encuentre.

La pregunta que la demo responde:

> **Ante un ajuste de diseño, ¿qué documentos quedan afectados y qué tan seguro
> estoy de no haber omitido ninguno?**

## Definición

- **Corpus sintético** de 16 documentos Markdown con nomenclatura
  `PRJ-AAAA-DIS-TIP-NNNN_RevX.md`, repartidos en área 3400 (flotación), 3500
  (distractor) y 0000 (transversal); dos contratos (C-01, C-02) y 7
  especialidades (EST, CIV, GEO, PIP, MEC, PRO, AMB).
- **Tres cambios de prueba** declarados en YAML: CHG-DEMO-01 (normativo sísmico),
  CHG-DEMO-02 (geotécnico), CHG-DEMO-03 (capacidad). El experto declara el
  **delta de parámetros**, no los documentos afectados.
- **Ground truth conocido** (`corpus/ground_truth.csv`) contra el que se validan
  todos los resultados.
- **Motor determinista** de reglas genéricas + curadas sobre un grafo NetworkX.
  Sin LLM en el camino crítico; `alcance_declarado` se usa como **semilla**, nunca
  como filtro.
- **Comparadores**: búsqueda por palabra clave y búsqueda semántica (embeddings
  OpenAI con fallback TF-IDF automático). El motor debe superarlos en recall
  (100% vs ~33% vs ~50%).
- **UI Streamlit** como **recorrido guiado en 5 pasos (wizard)**, orientado al
  **gestor de proyecto** (rol fijo, no ingeniero), en `wizard.py`:
  1 · Verificar base (listado + desplegable para ver el contenido de cada
  documento), 2 · Procesar corpus (diccionario → ingesta → grafo; la tabla del
  diccionario **solo aparece tras generarla**; línea base precomputada como
  respaldo discreto), 3 · Definir el cambio (3 propuestos o describirlo: el LLM
  lo redacta y valida contra el catálogo), 4 · Análisis por capas (palabra clave
  → semántica → motor, **incremental y uno a uno** con racional), 5 · Aceptar ·
  documentar · próximos pasos (con LLM). **Evaluación incremental por capas de
  valor** (33% → 50% → 100%).

## Arquitectura

```
demo-impacto/
├── wizard.py                    # Streamlit, recorrido guiado en 5 pasos (entry point)
├── requirements.txt
├── .env.example                 # ANTHROPIC_API_KEY / OPENAI_API_KEY (opcional)
├── diseno_demo_v3.md            # diseño del recorrido (vigente)
├── backup/                      # artefactos anteriores (app.py v2, diseños v1/v2, .bak)
├── config/
│   ├── diccionario_parametros.yaml
│   ├── dominios.yaml
│   ├── taxonomia.yaml
│   └── reglas/rt_genericas.yaml, rt_curadas.yaml
├── corpus/
│   ├── registro.csv
│   ├── ground_truth.csv
│   ├── docs/                    # 16 archivos .md generados
│   └── cambios/CHG-DEMO-01.yaml, CHG-DEMO-02.yaml, CHG-DEMO-03.yaml
├── src/
│   ├── modelos.py               # dataclasses de dominio
│   ├── extraccion.py            # extracción determinista -> ficha
│   ├── grafo.py                 # grafo NetworkX + rutas de propagación
│   ├── motor.py                 # reglas + evaluación (determinista)
│   ├── baseline.py              # palabra clave + semántica (también por delta/query)
│   ├── semantica.py             # embeddings OpenAI (fallback TF-IDF) + búsqueda por texto
│   ├── metricas.py              # recall/precisión/confusiones
│   ├── auditor.py               # auditoría de ingesta (celdas huérfanas) + generación de diccionario
│   ├── agente.py                # redacción de cambios/próximos pasos (traduce, nunca decide)
│   └── ui_common.py             # helpers de UI compartidos (wizard.py)
├── data/                        # fichas.json, grafo.json, embeddings.db (commiteados)
└── scripts/
    ├── generar_corpus.py
    ├── verificar_corpus.py
    └── precomputar.py
```

- **Grafo**: nodos = documentos + parámetros + normas; aristas `DEFINE`, `USA`,
  `REFERENCIA`, `CONTIENE`. La propagación fluye del nodo referenciado al que
  referencia (de la raíz hacia las hojas).
- **Motor**: 1) reglas deterministas, 2) propagación por REFERENCIA (hasta 4
  saltos), 3) reglas curadas, 4) resto = FUERA con razón, 5) cruces de contrato
  -> notificaciones de interfaz.
- **Modo caché**: fichas y embeddings precomputados y commiteados en `data/`.
  La app arranca sin API. La línea base sirve de **respaldo discreto** en el paso
  2 y de referencia reproducible; un checkbox permite re-extraer en vivo.
- **Sin base vectorial, sin motor de grafos dedicado, sin RAG como motor**: a
  esta escala agregan superficie de falla sin beneficio.
- **Agente LLM opcional**: un LLM de Anthropic redacta el cambio propio (paso 3)
  y propone próximos pasos (paso 5), pero **nunca decide impacto**. Cada término
  que menciona se valida contra el catálogo (parámetros/normas) antes de evaluar;
  la evaluación siempre la hace el motor determinista de reglas + grafo. Sin
  `ANTHROPIC_API_KEY` cae a un parser/plantilla determinista offline. Ver
  `src/agente.py` y `tests/test_agente.py`.

## Estado actual

La demo está **terminada y verificada**:

- **Entry point**: `streamlit run wizard.py` (corre 100% offline en modo caché).
- **Recorrido completo** de 5 pasos probado de punta a punta (AppTest del happy
  path): verificar base → precargar/procesar → definir cambio → análisis por
  capas (33% → 50% → 100%) → aceptar/documentar/próximos pasos.
- **Determinismo del motor garantizado**: `_resolver_dominio` itera el orden de
  declaración del delta (listas, nunca sets); en empate gana el dominio del
  último parámetro. Verificado con `PYTHONHASHSEED` 0/1/42/123/999.
- **Suite**: `tests/test_wizard.py` (15 tests AppTest/unit, ~8s),
  `tests/test_agente.py`, `tests/test_auditor.py` (47 tests en total, sin red).
- **Backend sin cambios** respecto al catálogo: extracción, grafo, motor, reglas,
  comparadores, métricas, auditor.
- **Artefactos anteriores archivados** en `backup/` (app.py v2, `test_app.py`,
  diseños v1/v2, y `.bak` de los documentos actualizados).

## Criterios de aceptación

1. CHG-DEMO-01 identifica 12/12 documentos impactados, incluidos los que no
   mencionan el parámetro.
2. Los 4 documentos FUERA quedan excluidos con razón registrada.
3. Se generan 3 notificaciones de interfaz hacia C-02.
4. El análisis incremental muestra ≥50 puntos de diferencia de recall entre
   búsqueda y motor.
5. CHG-DEMO-02 corre sin modificar código y produce un conjunto distinto.
6. La app arranca en modo caché sin conexión a la API.
7. `Reiniciar demo` vuelve al paso 1 con estado limpio (cambio, evaluaciones y
   próximos pasos eliminados).

## Reglas de trabajo

- Correr dentro del venv local: `.venv/bin/python`, `.venv/bin/streamlit`.
- Verificar con `scripts/verificar_corpus.py` (V1–V7) después de tocar el corpus.
- No usar LLM en el camino crítico; la demo debe correr offline. Embeddings
  **OpenAI** (fallback TF-IDF automático si no hay `OPENAI_API_KEY`/red).
- Los docs 7, 8, 9, 10, 11 y 12 no deben contener formas léxicas del dominio
  sísmico (ver V1) — de eso depende el mensaje M1.
- `alcance_declarado` es semilla, nunca filtro.
- El motor debe ser **determinista**: nunca iterar sets para desempates/decisiones
  (el hash seed del proceso cambia el orden); iterar siempre listas en orden de
  declaración.
- El entry point vigente es `wizard.py`; `src/ui_common.py` es el lugar para el
  código compartido de UI.
- Tests **breves y puntuales**: AppTest mínimos (uno por escenario) + unit de la
  lógica pura; priorizar el happy path. Los tests que no necesitan red deben
  neutralizar embeddings/LLM con un fixture `_offline` (monkeypatch de
  `src.semantica._openai_embedding` y `src.agente.hay_llm`/`src.auditor.hay_llm`).
- `tests/test_wizard.py` respalda y restaura `data/` tras cada test
  (`_restaurar_data`) para no contaminar el resto de la suite.