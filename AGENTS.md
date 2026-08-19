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

- **Corpus sintético** de 30 documentos Markdown con nomenclatura
  `PRJ-AAAA-DIS-TIP-NNNN_RevX.md`, repartidos en área 3400 (flotación), 3500
  (distractor) y 0000 (transversal); dos contratos (C-01, C-02) y 9
  especialidades (EST, CIV, GEO, PIP, MEC, PRO, AMB, ELE, HID).
- **Cinco cambios de prueba** declarados en YAML: CHG-DEMO-01 (normativo sísmico),
  CHG-DEMO-02 (geotécnico), CHG-DEMO-03 (capacidad), CHG-DEMO-04 (eléctrico) y
  CHG-DEMO-05 (hidráulico). El experto declara el **delta de parámetros**, no los
  documentos afectados.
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
   respaldo discreto; el grafo se abre en pantalla completa con zoom +/−/1:1,
   rueda y arrastre vía `st.html` sobre el `st.graphviz_chart` nativo — el zoom
   nativo de Streamlit viene desactivado en su frontend), 3 · Definir el cambio
   (5 propuestos o describirlo: el LLM lo redacta y valida contra el catálogo),
   4 · Análisis por capas (palabra clave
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
│   ├── manifiesto.yaml            # fuente única: sin_huella, árbol esperado, ground truth
│   ├── docs/                    # 30 archivos .md generados
│   └── cambios/CHG-DEMO-01..05.yaml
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
- **Backend data-driven**: áreas/especialidades/tipos en `config/taxonomia.yaml`,
  dominios en `config/dominios.yaml`, parámetros en `config/diccionario_parametros.yaml`,
  reglas curadas en `config/reglas/rt_curadas.yaml`, cambios y ground truth en
  `corpus/manifiesto.yaml`. Sumar un frente (área + especialidad) es solo config.
- **Artefactos anteriores archivados** en `backup/` (app.py v2, `test_app.py`,
  diseños v1/v2, y `.bak` de los documentos actualizados).

## Criterios de aceptación

1. CHG-DEMO-01 identifica los 24 documentos impactados (motor 23/24 en caché; el
   doc restante — MEC-DTS-0118 — depende de la regla curada RT-7-003 que se crea
   en vivo), incluidos los que no mencionan el parámetro.
2. Los 6 documentos FUERA quedan excluidos con razón registrada.
3. Se generan notificaciones de interfaz hacia C-02 en los cambios con cruce.
4. El análisis incremental muestra ≥50 puntos de diferencia de recall entre
   búsqueda y motor (CHG-01: keyword 17% → motor 96%).
5. CHG-DEMO-02/03/04/05 corren sin modificar código y producen conjuntos distintos
   (5+4, 2, 7+2 y 5+1 documentos, respectivamente).
6. La app arranca en modo caché sin conexión a la API.
7. `Reiniciar demo` vuelve al paso 1 con estado limpio (cambio, evaluaciones y
   próximos pasos eliminados).

## Reglas de trabajo

- Correr dentro del venv local: `.venv/bin/python`, `.venv/bin/streamlit`.
- Verificar con `scripts/verificar_corpus.py` (V1–V7) después de tocar el corpus.
- No usar LLM en el camino crítico; la demo debe correr offline. Embeddings
  **OpenAI** (fallback TF-IDF automático si no hay `OPENAI_API_KEY`/red).
- Los docs declarados en `manifiesto.yaml > sin_huella` no deben contener formas
  léxicas del dominio sísmico (ver V1) — de eso depende el mensaje M1.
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