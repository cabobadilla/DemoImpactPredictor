# Demo ImpactPredictor

Demostración ejecutable y desatendida de identificación **completa y trazable**
del impacto de un cambio de diseño sobre una base de documentos de ingeniería.

> **Ante un ajuste de diseño, ¿qué documentos quedan afectados y qué tan seguro
> estoy de no haber omitido ninguno?**

Un motor determinista de reglas + grafo identifica el impacto que **se hereda,
se propaga entre especialidades y cruza contratos**, aunque ninguna búsqueda
textual lo encuentre.

## Cómo arrancar

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run wizard.py
#or
.venv/bin/streamlit run wizard.py
```

La app **corre 100% offline**: fichas, grafo y embeddings están precomputados en
`data/` (fichas.json, grafo.json, embeddings.db). No requiere conexión a API para
la demo.

## El recorrido guiado en 5 pasos

La demo es un **wizard** orientado al **gestor de proyecto** (rol fijo): te lleva
paso a paso por el proceso, de modo que **entiendes cómo funciona** mientras
**ves el valor** que genera. Sin pestañas paralelas; la barra lateral muestra el
mapa de progreso y puedes volver a pasos ya completados.

| Paso | Nombre | Qué haces tú |
|---|---|---|
| **1** | Verificar la base | Ves el listado de los 30 documentos y puedes **abrir el contenido crudo** de cualquiera con un desplegable |
| **2** | Procesar el corpus | Generas el diccionario de parámetros → procesas (ingesta + grafo + embeddings), o cargas la **línea base precomputada** y continúas |
| **3** | Definir el cambio | Eliges uno de los 5 cambios de prueba o **describes el tuyo** (el LLM lo redacta y valida contra el catálogo) |
| **4** | Análisis por capas | Un botón ejecuta **palabra clave → semántica → motor** uno a uno, con tabla de recall incremental y el racional de herencia en el grafo |
| **5** | Aceptar y documentar | Aceptas el resultado, lo documentas y revisas los **próximos pasos** propuestos (LLM o plantilla) |

### Evaluación incremental por capas de valor

El análisis no se entrega de una vez: cada capa se ejecuta en orden dentro del
paso 4 y muestra **qué suma sobre la anterior**:

```
Capa 1 · palabra clave   →  lo que está escrito            ≈ 33%
Capa 2 · semántica       →  + similitud conceptual          ≈ 50%
Capa 3 · grafo + reglas  →  + herencia, propagación, cruce  = 100% con ruta y razón
```

La diferencia de ≥50 puntos de recall entre búsqueda y motor es el valor
incremental que la demo demuestra.

## La demo en una línea

1. En **Verificar la base** el gestor revisa el listado de documentos y abre el
   contenido de cualquiera para entender de dónde saldrá el impacto.
2. En **Procesar el corpus** jala la base: `1 · Generar diccionario` (el auditor
   escanea los `.md`) → `2 · Procesar documentos` (ingesta → fichas → grafo →
   embeddings). Hay un respaldo **Cargar línea base precomputada y continuar**.
3. En **Definir el cambio** elige CHG-DEMO-01 (normativo sísmico) o describe el
   suyo en lenguaje natural; la herramienta lo redacta y lo valida contra el
   catálogo.
4. En **Análisis por capas** el motor devuelve **23 DENTRO** (de los cuales
   varios no mencionan el parámetro), **7 FUERA** con razón registrada, y genera
   **notificaciones de interfaz hacia C-02**.
5. En **Aceptar y documentar** guarda el resultado y revisa los **próximos
   pasos**; con **Probar otro cambio** pasa a CHG-DEMO-02 (geotécnico),
   CHG-DEMO-03 (capacidad), CHG-DEMO-04 (eléctrico) o CHG-DEMO-05 (hidráulico)
   y ve un conjunto de impacto distinto **sin reprocesar el corpus**.

**Reiniciar demo** (barra lateral) vuelve al paso 1 con estado limpio: cambio,
evaluaciones y próximos pasos eliminados.

## Opcional: LLM (nunca en el camino crítico)

- **Paso 3 · Definir el cambio**: si describes tu cambio, el LLM lo redacta como
  delta de parámetros y lo valida contra el catálogo (nunca inventa códigos).
- **Paso 5 · Próximos pasos**: el LLM redacta las siguientes acciones a partir de
  la evaluación del motor; sin API cae a una plantilla determinista offline.

En ambos casos el LLM **solo redacta y valida**; el análisis de impacto lo hace
siempre el motor determinista de reglas + grafo.

```bash
cp .env.example .env
# edita .env y pon tu ANTHROPIC_API_KEY y/o OPENAI_API_KEY
```

- **ANTHROPIC_API_KEY** — clave de Anthropic (https://console.anthropic.com/).
- **ANTHROPIC_MODEL** — por defecto `claude-sonnet-4-5`.
- **OPENAI_API_KEY** — embeddings de la comparación semántica; sin ella se usa
  TF-IDF offline automáticamente.

## Rol del usuario

El usuario de la demo es el **gestor de proyecto**: recibe la solicitud de cambio
del **ingeniero** y necesita **detectar el impacto** sobre los documentos de
ingeniería para luego confirmarlo con los especialistas. El motor propone y
explica; la confirmación final de cada impacto la hace el gestor con los
especialistas.

## Estructura

```
├── wizard.py                  # Streamlit, recorrido guiado en 5 pasos (entry point)
├── requirements.txt
├── .env.example               # ANTHROPIC_API_KEY / OPENAI_API_KEY
├── diseno_demo_v3.md          # diseño del recorrido (vigente)
├── backup/                    # artefactos anteriores (app.py v2, diseños v1/v2, .bak)
├── config/                    # diccionario de parámetros, dominios, taxonomía, reglas
├── corpus/                    # registro, ground_truth, manifiesto, 30 docs, cambios YAML
├── src/
│   ├── modelos.py             # dataclasses de dominio
│   ├── extraccion.py          # extracción determinista → ficha
│   ├── grafo.py               # grafo NetworkX + propagación
│   ├── motor.py               # reglas + evaluación (determinista)
│   ├── agente.py              # redacción de cambios/próximos pasos: LLM, nunca decide
│   ├── baseline.py            # palabra clave + semántica (también por delta/query)
│   ├── semantica.py           # embeddings OpenAI (fallback TF-IDF)
│   ├── metricas.py            # recall/precisión/confusiones
│   └── ui_common.py           # helpers de UI compartidos (wizard.py)
├── tests/
│   ├── test_wizard.py         # tests AppTest/unit del wizard v3
│   ├── test_agente.py
│   └── test_auditor.py
├── data/                      # fichas.json, grafo.json, embeddings.db (commiteados)
└── scripts/
    ├── generar_corpus.py
    ├── verificar_corpus.py    # V1–V7
    └── precomputar.py         # regenera caché
```

## Regenerar la caché

```bash
.venv/bin/python scripts/precomputar.py
```

Solo es necesario tras modificar corpus o diccionarios. La verificación del
corpus corre con `.venv/bin/python scripts/verificar_corpus.py`.