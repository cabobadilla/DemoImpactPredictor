# Diseño de Demo v3 — Identificación de Impacto de Cambios de Diseño

**Destinatario:** agente implementador
**Entregable:** aplicación Streamlit ejecutable, con corpus propio, lista para presentar
**Versión:** 3 (los diseños v1/v2 quedan archivados en `backup/`)
**Cambio central:** la demo es un **recorrido guiado en 5 pasos** (`wizard.py`)
orientado al **gestor de proyecto**, sin apuesta ni adjudicación:
**verificar → procesar → definir el cambio → analizar por capas → aceptar y
documentar**.

---

## 1. Contexto

Un proyecto minero de gran escala en fase de Diseño de Alto Nivel produce miles de
documentos técnicos. Durante esta fase aparecen cambios de diseño de forma continua:
una norma que se actualiza, una campaña geotécnica que entrega valores nuevos, un equipo
adjudicado con cargas mayores, un criterio del dueño que se modifica.

Cada cambio obliga a responder una pregunta con consecuencias contractuales y de plazo:

> **¿Qué documentos del diseño quedan afectados por este cambio, y qué tan seguro estoy de no haber omitido ninguno?**

Hoy esa pregunta la responde un **experto de diseño por contrato** con tres puntos ciegos
estructurales:

- **El impacto se hereda, no se menciona.** Un plano de fundaciones no contiene la palabra
  "sísmico": solo referencia la memoria de cálculo que sí usa el coeficiente sísmico.
  Ninguna búsqueda textual lo encuentra.
- **El impacto se propaga entre especialidades.** Estructuras arrastra a civil, que
  arrastra a soportería de piping, que arrastra a canalizaciones eléctricas.
- **El impacto cruza contratos.** Cuando el cambio nace en C-01 y su segunda ola cae en
  documentos de C-02, nadie tiene visibilidad ni mandato sobre esa frontera.

### 1.1 El usuario de la demo es el gestor de proyecto

El **gestor de proyecto** recibe la solicitud de cambio del **ingeniero** y debe decidir
**qué documentos se afectan** y **cuánto confiar en que no se le escapa ninguno**, para
luego confirmarlo con los especialistas. No es el ingeniero que conoce cada parámetro:
necesita una herramienta que lo **guíe paso a paso** y le muestre **de dónde sale cada
conclusión** para poder defenderla.

Por eso la demo:
1. **Primero verifica la base** (qué documentos hay y de dónde saldrá el impacto).
2. **Luego construye el corpus en vivo** (diccionario → ingesta → grafo → embeddings).
3. **Después ejecuta el análisis incremental por capas** y muestra qué gana la
   herramienta sobre la búsqueda de texto, capa a capa.
4. **Finalmente acepta y documenta** el resultado con próximos pasos.

---

## 2. Objetivo de la demo

> **Demostrar que un ajuste de diseño introducido sobre una base de documentos se identifica de forma completa y trazable, incluyendo los documentos donde el impacto no es evidente, y que el gestor puede confiar en el resultado porque ve cómo se construye capa a capa.**

### 2.1 Los tres mensajes

| # | Mensaje | Cómo se demuestra en pantalla |
|---|---|---|
| **M1** | La búsqueda no basta: el impacto heredado es invisible al texto | Las capas del paso 4: palabra clave ~33% → semántica ~50% → motor 100%, sobre el mismo cambio |
| **M2** | El impacto cruza contratos, y ahí es donde hoy se pierde | 3 documentos impactados pertenecen a C-02, que el experto no declaró en su alcance |
| **M3** | El mecanismo es general, no un detector de un tipo de cambio | Un segundo cambio de gatillo distinto corre sobre el mismo motor, sin tocar código, y produce un conjunto de impacto distinto |

(Cada conclusión es auditable por documento — regla, ruta de propagación y evidencia —
se muestra como parte del racional en el paso 4.)

---

## 3. La narrativa del gestor de proyecto

> **"Un ingeniero te manda un cambio de diseño. Tú solo ves el delta (qué parámetro cambió),
> nunca la lista de documentos afectados — eso es justo lo que tienes que descubrir. La
> herramienta te lleva de la mano: primero verificas la base documental, la procesas,
> defines el cambio, ejecutas el análisis por capas y al final lo aceptas y lo documentas."**

Cada paso del recorrido es un **verbo del gestor**: verificar → procesar → definir →
analizar → aceptar.

---

## 4. El recorrido guiado en 5 pasos (wizard)

### 4.1 Navegación

- **Sin pestañas paralelas.** La app muestra un solo paso a la vez.
- Barra lateral = **mapa de progreso**: pasos numerados con ✓ cuando se completan, el
  actual resaltado, y saltables.
- Botones **← Anterior / Siguiente →** al pie de cada paso.
- **Reiniciar demo** en la sidebar vuelve al paso 1 con estado limpio.

### 4.2 Los pasos

| Paso | Nombre | Qué ves / qué haces | Mensaje |
|---|---|---|---|
| **1** | **Verificar la base** | Métricas del corpus (30 documentos, 2 contratos, 9 especialidades), listado de documentos y un **desplegable para abrir el contenido crudo** de cualquiera. Expander "¿Qué es un documento de la base?". | Contexto y promesa |
| **2** | **Procesar el corpus** | El gestor jala el corpus: `1 · Generar diccionario` (el auditor escanea los `.md` y propone parámetros y sinónimos) → `2 · Procesar documentos` (ingesta → fichas → grafo → embeddings). Atajo discreto "**Cargar línea base precomputada y continuar**" (salta al paso 3) cuando `data/` ya existe. El grafo resultante se ve en pantalla completa con botones de **zoom +/−/1:1**, rueda y arrastre (JS inline vía `st.html` sobre el `st.graphviz_chart` nativo, layout graphviz conservado). | El pipeline es real, no una foto |
| **3** | **Definir el cambio** | 5 cambios de prueba (CHG-DEMO-01..05) o **describir el cambio propio**: el LLM lo redacta como delta de parámetros y lo valida contra el catálogo (`agente.traducir_cambio`); sin API cae a un parser determinista. Tarjeta del cambio elegido. | El input es solo lo que el ingeniero sabe |
| **4** | **Análisis por capas** | Un botón ejecuta **palabra clave → semántica → motor** uno a uno dentro de `st.status`. Resultado tri-estado (DENTRO/REVISAR/FUERA) con regla + ruta + evidencia, racional de herencia en el grafo, notificaciones hacia C-02 y tabla de recall incremental (33% → 50% → 100%). | **M1 + M2** |
| **5** | **Aceptar y documentar** | Resumen del resultado, botón **Aceptar** y **documentación del análisis**; **próximos pasos** (`agente.proponer_proximos_pasos`, LLM o plantilla). **Probar otro cambio** vuelve al paso 3 sin reprocesar el corpus. | **M3** |

### 4.3 Evaluación incremental por capas de valor

Cada capa se ejecuta en orden dentro del paso 4 y muestra **qué suma sobre la anterior**:

```
Capa 1 · palabra clave   →   lo que está escrito (solo términos literales)   ≈ 33%
Capa 2 · semántica       →   + similitud conceptual (embeddings/TF-IDF)      ≈ 50%
Capa 3 · grafo + reglas  →   + herencia, propagación entre especialidades,
                             cruce de contratos, con ruta y razón registrada = 100%
```

La diferencia de ≥50 puntos de recall entre búsqueda y motor es el valor incremental
que la demo demuestra.

---

## 5. Principios de diseño

| Principio | Regla |
|---|---|
| **Recorrido guiado** | Un solo paso visible a la vez; mapa de progreso en la sidebar; Anterior/Siguiente. No hay pestañas paralelas. |
| **Jalar/generar el corpus** | La demo **arranca con los documentos crudos** (`.md`) y el gestor construye el corpus en el paso 2: generar diccionario → procesar. La línea base precomputada (`data/`) queda como **respaldo discreto** con atajo "cargar y continuar". |
| **Modo caché** | La app corre 100% offline. Fichas, grafo y embeddings precomputados en `data/`. Embeddings **OpenAI** con fallback TF-IDF automático si no hay clave/red. |
| **Evaluación incremental** | El análisis se ejecuta capa a capa (palabra clave → semántica → motor), cada capa con su botón y su delta sobre la anterior. El valor se ve acumularse, no se entrega de una vez. |
| **Rol gestor como narrativa** | Cada paso es un verbo del gestor. El ingeniero "manda el cambio"; el gestor lo define, analiza y acepta. |
| **Sin LLM en el camino crítico** | La evaluación siempre la hace el motor determinista. El LLM (opcional) solo redacta/valida el cambio propio (paso 3) y propone próximos pasos (paso 5). |
| **`alcance_declarado` es semilla, nunca filtro** | De esto depende el mensaje M2. |
| **Helpers de UI compartidos** | `src/ui_common.py` concentra el código compartido de UI usado por `wizard.py`. |
| **Determinismo del motor** | Nunca iterar sets para desempates/decisiones (el hash seed del proceso cambia el orden); iterar listas en orden de declaración. |
| **Reiniciar demo** | Vuelve al paso 1, limpia el cambio seleccionado, las evaluaciones y los próximos pasos. |

### 5.1 Qué NO cambia (backend intacto)

- `src/*`: extracción, grafo, motor, reglas, comparadores, métricas, auditor. Se
  **añaden** funciones: búsquedas por delta/query en `baseline.py` y `semantica.py`,
  redacción/próximos pasos en `agente.py`, y `ui_common.py`.
- `scripts/*`: generar_corpus, verificar_corpus (V1–V7), precomputar.
- `config/*`: diccionario, dominios, taxonomía, reglas genéricas y curadas.
- `corpus/*`: 30 documentos, registro, ground truth, manifiesto, cambios YAML.

---

## 6. Orden de construcción y criterios de aceptación

| Etapa | Construir | Terminado cuando |
|---|---|---|
| **U1** | `diseno_demo_v3.md` + `AGENTS.md` | Diseño aprobado y traza de trabajo actualizada |
| **U2** | `src/ui_common.py` + búsquedas por delta/query + próximos pasos | Helpers compartidos usables desde wizard.py |
| **U3** | `wizard.py`: pasos 1–3 (verificar, procesar, definir cambio) | El gestor abre documentos, procesa o precarga, y define el cambio |
| **U4** | `wizard.py`: pasos 4–5 (análisis por capas, aceptar/documentar) | Palabra clave → semántica → motor con deltas visibles + próximos pasos |
| **U5** | `tests/test_wizard.py` | Suite completa pasa (46 tests) |
| **U6** | README + verificación final | Tercero ejecuta `streamlit run wizard.py` y presenta sin intervención |

### Criterios de aceptación

> **1.** CHG-DEMO-01 identifica 12/12 documentos impactados, incluidos los que no mencionan el parámetro.
> **2.** Los cuatro documentos FUERA quedan correctamente excluidos, cada uno con razón registrada.
> **3.** Se generan 3 notificaciones de interfaz hacia C-02.
> **4.** El análisis incremental muestra ≥50 puntos de diferencia de recall entre búsqueda (capas 1–2) y motor (capa 3).
> **5.** CHG-DEMO-02 corre sin modificar código y produce un conjunto de impacto distinto.
> **6.** La aplicación arranca en modo caché, sin conexión a la API.
> **7.** `Reiniciar demo` vuelve al paso 1 con estado limpio (cambio, evaluaciones y próximos pasos eliminados).
> **8.** El gestor puede completar el recorrido guiado de principio a fin sin pestañas paralelas.

---

## 7. Errores que anulan la demo

| Error | Consecuencia |
|---|---|
| Que los documentos 7, 8, 9, 10 u 11 mencionen el parámetro afectado | Las capas 1–3 pierden el contraste y la demo se queda sin argumento |
| Aplicar el `alcance_declarado` como filtro en lugar de semilla | Se pierde M2, el diferencial del producto |
| Declarar los dos contratos en el alcance del cambio | Mismo efecto |
| Depender de la API en vivo durante la presentación | Riesgo de falla en el peor momento |
| Reportar solo el recall global | Oculta qué mecanismo produce el valor |
| Iterar sets en el motor para desempates | Resultados no deterministas entre corridas |

---

## 8. Condiciones del entorno de demostración

Describirlas al abrir la presentación.

| Elemento | Condición en la demo |
|---|---|
| **Corpus** | Sintético, 30 documentos, con ground truth conocido. Permite verificar cada resultado contra la respuesta correcta |
| **Formato** | Markdown con la estructura técnica real de un documento de ingeniería |
| **Fuente** | Archivos locales; el gestor construye la base procesada en el paso 2 (determinista, sin riesgo) |
| **Reglas de dependencia** | Precargadas en el catálogo de reglas genéricas + curadas |
| **Alcance de la respuesta** | Identificación y clasificación del impacto: qué documentos, por qué regla, por qué ruta y con qué evidencia |

La pregunta que la demo responde, y la única que promete responder:

> **Ante un ajuste de diseño, ¿qué documentos quedan afectados y qué tan seguro estoy de no haber omitido ninguno?**