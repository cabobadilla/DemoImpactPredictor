# -*- coding: utf-8 -*-
"""Demo ImpactPredictor — recorrido guiado en 5 pasos (wizard.py, diseño v3).

Flujo para el **gestor de proyecto**, sin pestañas:
1 · Verificar la base documental (los 30 documentos crudos).
2 · Procesar el corpus (diccionario → ingesta → grafo; línea base como respaldo).
3 · Definir el cambio (5 propuestos o describirlo: el LLM lo redacta y valida).
4 · Análisis por capas (palabra clave → semántica → motor), incremental y con racional.
5 · Aceptar · documentar el análisis · próximos pasos (con LLM si hay API).

El valor está en el **grafo** y en los **análisis incrementales** por capas.
Backend determinista intacto (src/*, config/*, data/*); modo caché offline.
"""
from __future__ import annotations

import os
import sys

import pandas as pd
import streamlit as st

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=True)

from src import agente, auditor, baseline  # noqa: E402
from src.motor import cargar_cambio  # noqa: E402
from src.ui_common import (  # noqa: E402
    CAMBIOS,
    ESTADOS_EXPLICACION,
    TAXONOMIA,
    _extraccion_dicc,
    _html_zoom_grafo,
    cargar_fichas,
    cargar_grafo,
    cargar_ground_truth,
    cargar_registro,
    corpus_precomputado,
    dot_grafo,
    evaluar_cambio,
    evaluar_motor,
    explicar_detalle,
    explicar_perdida,
    leyenda_grafo,
    metricas_metodo,
    mostrar_diccionario,
    mostrar_metodo,
    nivel_impacto,
    procesar_corpus,
    render_tabla_resultados,
    tarjeta_cambio,
)

st.set_page_config(page_title="Evaluador de Impacto", layout="wide")

PASOS = [
    ("1", "Verificar base"),
    ("2", "Procesar corpus"),
    ("3", "Definir cambio"),
    ("4", "Análisis por capas"),
    ("5", "Aceptar · Cierre"),
]

FORMATO_CAMBIOS = {
    "CHG-DEMO-01": "CHG-DEMO-01 (normativo sísmico)",
    "CHG-DEMO-02": "CHG-DEMO-02 (geotécnico)",
    "CHG-DEMO-03": "CHG-DEMO-03 (capacidad)",
    "CHG-DEMO-04": "CHG-DEMO-04 (eléctrico)",
    "CHG-DEMO-05": "CHG-DEMO-05 (hidráulico)",
}


def estado_wizard() -> dict:
    if "wizard" not in st.session_state:
        st.session_state.wizard = {
            "paso": 1,
            "diccionario_generado": False,
            "corpus_procesado": False,
            "cambio": "CHG-DEMO-01",   # id de un cambio de prueba o "CUSTOM"
            "traduccion": None,        # dict de agente.traducir_cambio si es cambio propio
            "analisis": None,          # {"k": [...], "s": [...], "ev": Evaluacion}
            "aceptado": False,
        }
    return st.session_state.wizard


def reiniciar_wizard() -> None:
    st.session_state.pop("wizard", None)
    st.session_state.pop("dicc_generado", None)
    for k in list(st.session_state.keys()):
        if k not in ("wizard",):
            del st.session_state[k]
    st.session_state.wizard = estado_wizard()


def cambio_activo(demo: dict):
    """Devuelve (cambio, es_propio). El cambio propio lo trae el agente NL.

    Si se eligió CUSTOM pero aún no hay traducción válida, devuelve (None, True)
    para que los pasos muestren un aviso en vez de intentar cargar CUSTOM.yaml.
    """
    if demo["cambio"] == "CUSTOM":
        tr = demo.get("traduccion")
        if tr and tr.get("cambio"):
            return tr["cambio"], True
        return None, True
    return cargar_cambio(demo["cambio"]), False


def _query_cambio(cambio) -> str:
    """Consulta textual para la capa semántica de un cambio propio."""
    nombres = [p.get("nombre_local", p.get("codigo", "")) for p in cambio.delta.get("parametros", [])]
    partes = [cambio.titulo] + nombres + cambio.normas_delta()
    return " ".join(p for p in partes if p)


@st.dialog("Grafo de gobernanza — pantalla completa", width="large")
def _abrir_grafo_fullscreen() -> None:
    """Modal casi a pantalla completa con el grafo; botones de zoom +/−, reset y pan."""
    st.caption(
        "Usa los botones **+ / − / 1:1** para hacer zoom, la rueda del mouse también "
        "funciona, y arrastra para navegar. Se conserva el layout original de graphviz."
    )
    st.graphviz_chart(dot_grafo(completo=True), use_container_width=True, height=800)
    st.html(_html_zoom_grafo(), unsafe_allow_javascript=True)


# ── Paso 1 · Verificar la base documental ────────────────────────────────
def paso_1_verificar_base() -> None:
    st.header("Paso 1 · Verificar la base documental")
    st.markdown(
        "Antes de analizar nada, confirma que la **base documental** de tu proyecto "
        "está completa. Estos son los 30 documentos crudos del área 3400 (flotación) "
        "y del área transversal: memorias, planos, especificaciones y datasheets de "
        "9 especialidades y 2 contratos."
    )

    registro = cargar_registro()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Documentos", len(registro))
    c2.metric("Contratos", registro["contrato"].nunique())
    c3.metric("Especialidades", registro["especialidad"].nunique())
    c4.metric("Cambios de prueba", len(CAMBIOS))

    st.subheader("Listado de documentos")
    st.dataframe(
        registro[["doc_number", "doc_title", "tipo", "especialidad", "area", "contrato", "revision"]]
        .rename(columns={"doc_number": "Documento", "doc_title": "Título", "tipo": "Tipo",
                         "especialidad": "Especialidad", "area": "Área", "contrato": "Contrato",
                         "revision": "Rev"}),
        width="stretch",
        hide_index=True,
    )
    st.caption("Verificado. Pulsa **Siguiente →** para procesar la base.")

    st.subheader("Ver contenido de un documento")
    st.caption(
        "Selecciona un documento para inspeccionar su texto crudo. Verás de dónde "
        "sale el grafo: parámetros definidos/usados, normas citadas y referencias."
    )
    num = st.selectbox(
        "Documento",
        registro["doc_number"].tolist(),
        format_func=lambda n: f"{n} — {registro.set_index('doc_number').loc[n, 'doc_title']}",
        key="sel_ver_doc",
    )
    fila = registro[registro["doc_number"] == num].iloc[0]
    with open(os.path.join(ROOT, "corpus", "docs", fila["archivo"]), encoding="utf-8") as f:
        contenido = f.read()
    with st.expander(f"Contenido completo de {num}", expanded=False):
        st.code(contenido, language="markdown")

    with st.expander("¿Qué es un documento de la base?"):
        st.markdown(
            "Cada documento es un Markdown real en `corpus/docs/` con nomenclatura "
            "`PRJ-AAAA-DIS-TIP-NNNN_RevX`. La herramienta **lee el texto** contra un "
            "diccionario de parámetros y construye el grafo de gobernanza. Nada se "
            "simula: el impacto que vas a ver sale de estos archivos."
        )


# ── Paso 2 · Procesar el corpus ──────────────────────────────────────────
def paso_2_procesar_corpus() -> None:
    st.header("Paso 2 · Procesar el corpus")
    st.markdown(
        "Los documentos crudos están en tu repositorio. Para que el motor pueda "
        "evaluar hay que **procesar la base**: generar el diccionario de parámetros "
        "(el auditor escanea los documentos y propone qué parámetros y con qué "
        "sinónimos aparecen) y luego extraer las fichas + construir el grafo + "
        "precomputar embeddings. Es determinista, offline y tarda segundos."
    )

    demo = estado_wizard()

    if not demo["diccionario_generado"]:
        if st.button("1 · Generar diccionario", type="primary", key="btn_diccionario",
                     help="El auditor escanea los documentos crudos y propone parámetros y sinónimos"):
            res = auditor.generar_diccionario_desde_corpus(usar_llm=auditor.hay_llm())
            st.session_state["dicc_generado"] = res
            demo["diccionario_generado"] = True
            st.success(f"✓ Diccionario generado: {len(res['diccionario'])} parámetros, "
                       f"{len(res['huerfanas'])} celdas sin mapear.")
            st.rerun()
    else:
        st.success("✓ Diccionario generado")
        if not demo["corpus_procesado"]:
            if st.button("2 · Procesar documentos", type="primary", key="btn_procesar",
                         help="Extrae fichas, construye el grafo y precomputa embeddings"):
                try:
                    dicc = st.session_state.get("dicc_generado", {}).get("diccionario")
                    resumen = procesar_corpus(dicc, usar_api=bool(os.environ.get("OPENAI_API_KEY")))
                    demo["corpus_procesado"] = True
                    st.success(f"✓ Corpus procesado: {resumen}")
                except RuntimeError as e:
                    st.error(str(e))
                st.rerun()
        else:
            st.success("✓ Corpus procesado")

    if not demo["corpus_procesado"]:
        st.caption("¿No quieres construirlo en vivo? Respaldo discreto:")
        if corpus_precomputado():
            if st.button("Cargar línea base precomputada y continuar", key="btn_precargar",
                         help="Restaura la línea base (fichas + grafo + embeddings) y pasa al paso 3"):
                demo["diccionario_generado"] = True
                demo["corpus_procesado"] = True
                demo["paso"] = 3
                st.session_state.pop("dicc_generado", None)
                st.rerun()
        else:
            st.caption("(No hay línea base precomputada: genera el diccionario y procesa.)")

    if demo["diccionario_generado"]:
        st.divider()
        st.subheader("Diccionario de parámetros — el catálogo que gobierna la ingesta")
        mostrar_diccionario(st.session_state.get("dicc_generado", {}).get("diccionario"))
    else:
        st.caption(
            "El diccionario de parámetros se generará aquí al pulsar **1 · Generar "
            "diccionario**: el auditor escanea los documentos crudos y propone cada "
            "parámetro con sus sinónimos."
        )

    if demo["corpus_procesado"]:
        st.divider()
        st.subheader("Grafo de gobernanza — el resultado de la ingesta")
        st.caption(
            "El grafo se construye leyendo cada documento: qué parámetros define o usa, "
            "qué normas cita y a qué otros documentos referencia. Es la base sobre la que "
            "el motor propaga el impacto."
        )
        grafo = cargar_grafo()
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Documentos", sum(1 for _, d in grafo.grafo.nodes(data=True) if d.get("tipo") == "documento"))
        m2.metric("Parámetros", sum(1 for _, d in grafo.grafo.nodes(data=True) if d.get("tipo") == "parametro"))
        m3.metric("Normas", sum(1 for _, d in grafo.grafo.nodes(data=True) if d.get("tipo") == "norma"))
        m4.metric("Relaciones", grafo.grafo.number_of_edges())
        c_graf, c_zoom = st.columns([3, 1])
        with c_graf:
            st.graphviz_chart(dot_grafo(completo=True))
        with c_zoom:
            if st.button("🔍 Ver grafo en pantalla completa", key="btn_grafo_fullscreen",
                         help="Abre el grafo en un modal grande; dentro puedes hacer zoom con la "
                              "rueda del mouse y arrastrar para navegar."):
                _abrir_grafo_fullscreen()
        leyenda_grafo()

        with st.expander("Auditoría de ingesta · ¿el diccionario ve todo lo que debería?"):
            dicc = st.session_state.get("dicc_generado", {}).get("diccionario") or _extraccion_dicc()
            textos_docs = {}
            for _, row in cargar_registro().iterrows():
                with open(os.path.join(ROOT, "corpus", "docs", row["archivo"]), encoding="utf-8") as f:
                    textos_docs[row["doc_number"]] = f.read()
            resultados = auditor.auditar_corpus(textos_docs, dicc, usar_llm=auditor.hay_llm())
            n_huerfanas = sum(r["n_huerfanas"] for r in resultados)
            c1a, c2a = st.columns(2)
            c1a.metric("Documentos con celdas huérfanas", len(resultados))
            c2a.metric("Celdas sin mapear al diccionario", n_huerfanas)
            if resultados:
                for resumen in sorted(resultados, key=lambda r: r["doc_number"]):
                    with st.expander(f"{resumen['doc_number']} — {resumen['n_huerfanas']} celda(s) sin mapear"):
                        for h in resumen["huerfanas"]:
                            sup = h.get("sugerencia")
                            if sup:
                                origen = "🤖 LLM" if sup.get("origen") == "llm" else "🔤 léxico"
                                st.markdown(
                                    f"- **`{h['celda']}`** = {h['valor']} {h['unidad']}".strip()
                                    + f" → sugiere `{sup['codigo']}` ({sup['nombre']}) con sinónimo "
                                    f"«{sup['sinonimo_sugerido']}» · _{origen}_"
                                )
                            else:
                                st.markdown(
                                    f"- **`{h['celda']}`** = {h['valor']} {h['unidad']}".strip()
                                    + " → sin candidato en el diccionario (revisión manual)"
                                )
            else:
                st.success("Todas las celdas de la sección 4 mapean al diccionario.")
    else:
        st.info("El grafo se construye al **procesar el corpus** (botones de arriba).")


# ── Paso 3 · Definir el cambio ───────────────────────────────────────────
def paso_3_definir_cambio() -> None:
    st.header("Paso 3 · Definir el cambio")
    st.markdown(
        "Ahora defines **qué cambia** en el diseño. Puedes elegir uno de los cambios "
        "de prueba **o describir tu propio cambio**: el LLM lo redacta como "
        "delta estructurado y lo valida contra el catálogo. Solo se evalúa lo que el "
        "motor puede resolver (reglas + grafo); el LLM **nunca decide** el impacto."
    )

    demo = estado_wizard()
    opciones = list(FORMATO_CAMBIOS.keys()) + ["CUSTOM"]
    formato = {**FORMATO_CAMBIOS, "CUSTOM": "Describir un cambio propio (LLM)"}
    cambio_id = st.radio(
        "¿Qué cambio quieres analizar?",
        opciones,
        format_func=lambda c: formato[c],
        index=opciones.index(demo["cambio"]) if demo["cambio"] in opciones else 0,
        key="radio_cambio",
    )
    demo["cambio"] = cambio_id

    if cambio_id != "CUSTOM":
        tarjeta_cambio(cambio_id)
        demo["traduccion"] = None
    else:
        st.markdown(
            "### Describe tu cambio\n"
            "Escribe en lenguaje natural qué parámetro o norma cambia y hacia dónde. "
            "La IA **identifica el parámetro afectado** y redacta el cambio estructurado; "
            "tú lo **revisas, editas el texto y aceptas**. Los términos fuera del "
            "catálogo se reportan y **no** entran al análisis."
        )
        texto = st.text_area(
            "Descripción del cambio",
            placeholder="Ej.: si sube el coeficiente sísmico en el área 3400 y la norma "
                        "NCh2369 pasa a la versión 2003, ¿qué documentos se afectan?",
            key="texto_cambio",
        )
        tiene_draft = bool(demo.get("traduccion"))
        if st.button(
            "↻ Re-redactar con IA" if tiene_draft else "Redactar con IA",
            type="primary",
            key="btn_redactar",
            help="La IA traduce tu descripción y valida contra el catálogo. Si editas el "
                 "texto, pulsa de nuevo para actualizar el borrador.",
        ):
            if not (texto and texto.strip()):
                st.info(
                    "Escribe primero qué cambia (p. ej. \"sube el coeficiente sísmico "
                    "en el área 3400\") y la IA redactará el cambio."
                )
            else:
                with st.status("Traduciendo descripción → cambio estructurado…", expanded=False) as sts:
                    tr = agente.traducir_cambio(texto)
                    sts.update(label="Traducción completada", state="complete")
                demo["traduccion"] = tr
                demo["analisis"] = None
                demo["aceptado"] = False
                st.session_state["traduccion_ultima"] = tr
                st.rerun()

        tr = demo.get("traduccion")
        if tr:
            origen = "LLM" if tr["origen"] == "llm" else "parser determinista (offline)"
            st.markdown(f"**Cambio redactado** (origen: {origen})")
            st.json({
                "parametros": [
                    {"codigo": p["codigo"], "direccion": p.get("direccion", "")}
                    for p in tr["cambio"].delta.get("parametros", [])
                ],
                "normas": tr["cambio"].delta.get("normas", []),
                "areas": tr["cambio"].alcance_declarado.get("areas", []),
                "contratos": tr["cambio"].alcance_declarado.get("contratos", []),
            })
            if tr["no_reconocidos"]:
                st.warning(
                    "El modelo mencionó términos fuera del catálogo que **no** se incluyeron: "
                    + ", ".join(f"`{x}`" for x in tr["no_reconocidos"])
                    + ". Solo se evalúa contra parámetros/normas conocidos."
                )
            if not (tr["cambio"].parametros_delta() or tr["cambio"].normas_delta()):
                st.info("No se detectaron parámetros ni normas. Ajusta la descripción y vuelve a redactar.")
            else:
                st.caption("Si quieres ajustarlo, edita la descripción y pulsa **↻ Re-redactar con IA**.")
                if st.button("✔ Usar este cambio y analizar", type="primary", key="btn_usar_cambio"):
                    demo["paso"] = 4
                    st.rerun()

    st.divider()
    st.markdown(
        "Con el cambio definido, **lanza el análisis**: el recorrido correrá las tres "
        "capas una a una (palabra clave → semántica → motor) y te explicará cada una."
    )


# ── Paso 4 · Análisis por capas ──────────────────────────────────────────
def _ejecutar_analisis(demo: dict, cambio, es_propio: bool):
    with st.status("Ejecutando análisis por capas…", expanded=True) as sts:
        st.write("**Capa 1 · Palabra clave** — busca los términos del delta escritos literalmente en cada documento.")
        if es_propio:
            k = list(baseline.buscar_palabra_clave_delta(cambio.delta)["doc_number"])
        else:
            k = list(baseline.buscar_palabra_clave(demo["cambio"])["doc_number"])
        st.write(f"→ {len(k)} documento(s) por texto literal.")

        st.write("**Capa 2 · Semántica** — similitud conceptual (embeddings; TF-IDF si no hay API).")
        if es_propio:
            s = list(baseline.buscar_semantica_query(_query_cambio(cambio), top_k=8)["doc_number"])
        else:
            s = list(baseline.buscar_semantica(demo["cambio"], top_k=8)["doc_number"])
        st.write(f"→ {len(s)} documento(s) por similitud.")

        st.write("**Capa 3 · Motor** — reglas deterministas + propagación por el grafo (hasta 4 saltos).")
        ev = evaluar_cambio(cambio) if es_propio else evaluar_motor(demo["cambio"])
        res = ev.resumen()
        st.write(f"→ {res['DENTRO']} DENTRO · {res['REVISAR']} REVISAR · {res['FUERA']} FUERA "
                 f"· {len(ev.notificaciones_interfaz)} cruces de contrato.")
        sts.update(label="Análisis completado", state="complete")

    demo["analisis"] = {"k": k, "s": s, "ev": ev, "cambio_id": cambio.change_id, "es_propio": es_propio}
    demo["aceptado"] = False


def paso_4_analisis() -> None:
    st.header("Paso 4 · Análisis por capas")
    if not estado_wizard()["corpus_procesado"]:
        st.warning("El corpus aún **no está procesado**. Ve al **paso 2 · Procesar corpus** y procesa los documentos.")
        return

    demo = estado_wizard()
    cambio, es_propio = cambio_activo(demo)
    if cambio is None:
        st.warning(
            "Aún no hay un cambio propio redactado. Ve al **paso 3 · Definir cambio**, "
            "describe el ajuste y pulsa **Redactar con IA** para aceptarlo y analizarlo."
        )
        return
    change_id = cambio.change_id

    st.markdown(
        f"Analizamos **{cambio.change_id}** con las tres capas, **en orden y una a una**: "
        "cada capa agrega información sobre la anterior. Las capas 1–2 leen **solo texto**; "
        "la capa 3 conoce las **relaciones entre documentos** (el grafo) y por eso ve lo "
        "que el texto no puede."
    )

    analisis = demo.get("analisis")
    if analisis is None or analisis.get("cambio_id") != change_id:
        st.info("Presiona **▶ Ejecutar análisis por capas** para correr la capa texto (1–2) y luego la capa grafo (3).")
        if st.button("▶ Ejecutar análisis por capas", type="primary", key="btn_analizar"):
            _ejecutar_analisis(demo, cambio, es_propio)
            st.rerun()
        return

    k, s, ev = analisis["k"], analisis["s"], analisis["ev"]

    # ── Tabla incremental por capa ───────────────────────────────────────
    st.subheader("Recall incremental por capa de valor")
    motor_d = {r.doc_number for r in ev.resultados if r.estado in ("DENTRO", "REVISAR")}
    filas = []
    for m, docs in (("1 · Palabra clave", k), ("2 · Semántica", s), ("3 · Motor (reglas+grafo)", sorted(motor_d))):
        mm = metricas_metodo(change_id, docs)
        filas.append({
            "Capa": m,
            "Documentos": len(docs),
            "Recall": f"{mm['recall']:.0%}" if mm["recall"] is not None else "n/d",
            "Precisión": f"{mm['precision']:.0%}" if mm["precision"] is not None else "n/d",
            "No ve": len(mm["perdidos"]),
            "Falsos +": len(mm["fp"]),
        })
    st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)
    if es_propio:
        st.caption(
            "Cambio propio: no tiene ground truth en el corpus, así que el recall se muestra "
            "como n/d. La comparación entre capas sigue siendo válida: el motor (capa 3) "
            "agrega los documentos que las capas de texto no ven."
        )
    else:
        st.caption(
            "La diferencia de ≥50 puntos de recall entre la búsqueda (capas 1–2) y el motor "
            "(capa 3) es el **valor incremental** que la demo demuestra: la búsqueda solo ve "
            "lo escrito; el motor alcanza el impacto que se hereda por el grafo."
        )

    # ── Capas de texto ───────────────────────────────────────────────────
    st.divider()
    st.subheader("Capas 1–2 · lo que la búsqueda de texto encuentra")
    mostrar_metodo(change_id, k, "1 · Palabra clave")
    mostrar_metodo(change_id, s, "2 · Semántica")

    gt = None
    if not es_propio:
        gt = cargar_ground_truth()
        gt = gt[(gt["change_id"] == change_id) & (gt["estado_esperado"].isin(["DENTRO", "REVISAR"]))]
    if gt is not None and len(gt):
        registro = cargar_registro().set_index("doc_number")
        fichas = cargar_fichas()
        filas_cob = []
        for _, row in gt.sort_values("doc_number").iterrows():
            num = row["doc_number"]
            filas_cob.append({
                "Documento": num,
                "Tipo": TAXONOMIA["tipos"].get(registro.loc[num, "tipo"], ""),
                "Palabra clave": "✓" if num in set(k) else "—",
                "Semántica": "✓" if num in set(s) else "—",
                "Por qué el texto no lo ve": explicar_perdida(num, row, fichas, None, set(cambio.parametros_delta())),
            })
        st.subheader("Matriz de cobertura (documentos que deberían detectarse)")
        st.dataframe(pd.DataFrame(filas_cob), width="stretch", hide_index=True)
        st.caption(
            "✓ = la capa detecta el documento; — = no. Los marcados con **—** no mencionan "
            "el cambio en su texto: su impacto se *hereda* por la cadena de referencias."
        )

    # ── Capa grafo ───────────────────────────────────────────────────────
    st.divider()
    st.subheader("Capa 3 · lo que el motor agrega sobre el texto")
    texto = set(k) | set(s)
    motor_d = {r.doc_number for r in ev.resultados if r.estado in ("DENTRO", "REVISAR")}
    solo_motor = sorted(motor_d - texto)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Palabra clave", len(k), help="Capa 1")
    c2.metric("Semántica", len(s), help="Capa 2")
    c3.metric("Motor (DENTRO+REVISAR)", len(motor_d), delta=f"+{len(solo_motor)} vs texto", help="Capa 3")
    c4.metric("Solo el motor", len(solo_motor), help="Documentos que ninguna búsqueda ve")
    if solo_motor:
        st.markdown("**Detectados solo por el motor** (herencia en el grafo): " + ", ".join(f"`{d}`" for d in solo_motor))
        st.caption(
            "Estos documentos **no mencionan** el parámetro: fueron alcanzados porque un "
            "documento que sí lo usa los referencia en la cadena de gobernanza. Ninguna "
            "búsqueda de texto los encuentra."
        )

    nivel, color_nivel, pct = nivel_impacto(ev)
    res = ev.resumen()
    st.markdown(
        f"### Nivel de impacto: **{nivel}** ({pct:.0%} de los documentos)"
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("DENTRO", res["DENTRO"], help=ESTADOS_EXPLICACION["DENTRO"])
    c2.metric("REVISAR", res["REVISAR"], help=ESTADOS_EXPLICACION["REVISAR"])
    c3.metric("FUERA", res["FUERA"], help=ESTADOS_EXPLICACION["FUERA"])

    if ev.notificaciones_interfaz:
        st.warning(f"⚠ Se detectaron {len(ev.notificaciones_interfaz)} cruces de contrato hacia C-02.")
        for n in ev.notificaciones_interfaz:
            st.write(f"  ⚑ **{n['doc_number']}** — {n['direccion']} ({n['estado']})")

    render_tabla_resultados(ev)

    st.subheader("Explicación por documento")
    st.caption("Selecciona un documento para entender **por qué** el motor lo incluye o lo descarta.")
    detalle = st.selectbox(
        "Documento",
        sorted(r.doc_number for r in ev.resultados),
        label_visibility="collapsed",
        key="sel_detalle",
    )
    r = next(x for x in ev.resultados if x.doc_number == detalle)
    explicar_detalle(r, ev, cargar_registro().set_index("doc_number"))

    with st.expander("Cómo funciona por dentro · el motor"):
        st.markdown(
            "El motor (`src/motor.py`) corre en cinco pasos:\n"
            "1. Reglas deterministas (RT-1, RT-3, RT-4, RT-5).\n"
            "2. Propagación por `REFERENCIA` hasta 4 saltos (RT-6).\n"
            "3. Reglas curadas de experto (RT-7-xxx).\n"
            "4. El resto = **FUERA** con razón registrada.\n"
            "5. Cruces de contrato → notificaciones de interfaz (RT-9).\n\n"
            "El `alcance_declarado` es **semilla**, nunca filtro: por eso el motor alcanza "
            "documentos de C-02 aunque el experto declaró solo C-01."
        )

    st.divider()
    c_ok, c_vuelta = st.columns(2)
    if c_ok.button("✓ Aceptar análisis y continuar", type="primary", key="btn_aceptar"):
        demo["aceptado"] = True
        demo["paso"] = 5
        st.rerun()
    if c_vuelta.button("↩ Probar otro cambio (mismo corpus)", key="btn_otro_cambio"):
        demo["analisis"] = None
        demo["aceptado"] = False
        demo["paso"] = 3
        st.rerun()


# ── Paso 5 · Aceptar · Cierre ────────────────────────────────────────────
def paso_5_cierre() -> None:
    st.header("Paso 5 · Aceptar · documentar y proponer próximos pasos")
    demo = estado_wizard()
    analisis = demo.get("analisis")

    if not analisis or not demo["aceptado"]:
        st.info("Acepta el análisis en el **paso 4** para documentarlo aquí.")
        return

    cambio, es_propio = cambio_activo(demo)
    if cambio is None:
        st.info(
            "El cambio propio ya no está redactado. Vuelve al **paso 3 · Definir cambio** "
            "para redactarlo de nuevo."
        )
        return
    ev = analisis["ev"]
    res = ev.resumen()
    nivel, _, pct = nivel_impacto(ev)

    st.markdown(
        f"### Análisis aceptado — {cambio.change_id}\n\n"
        f"**{cambio.titulo}** · nivel de impacto **{nivel}** ({pct:.0%} de los documentos).\n\n"
        f"El motor determinista (reglas + grafo) es la **fuente de verdad**. La capa texto "
        f"y la semántica solo se usaron como **contraste** para mostrar qué se pierde "
        "cuando se busca por texto."
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("DENTRO", res["DENTRO"])
    c2.metric("REVISAR", res["REVISAR"])
    c3.metric("FUERA", res["FUERA"])
    c4.metric("Cruces a C-02", len(ev.notificaciones_interfaz))

    st.subheader("Resumen del análisis por capas")
    filas_ok = []
    for etiqueta, docs in (("Palabra clave", analisis["k"]), ("Semántica", analisis["s"]),
                           ("Motor (DENTRO+REVISAR)", [r.doc_number for r in ev.resultados if r.estado != "FUERA"])):
        mm = metricas_metodo(cambio.change_id, docs)
        filas_ok.append({
            "Capa": etiqueta,
            "Documentos": len(docs),
            "Recall": f"{mm['recall']:.0%}" if mm["recall"] is not None else "n/d",
            "No ve": len(mm["perdidos"]),
        })
    st.dataframe(pd.DataFrame(filas_ok), width="stretch", hide_index=True)

    st.subheader("Documentos impactados (DENTRO + REVISAR)")
    render_tabla_resultados(ev)

    st.divider()
    st.subheader("Próximos pasos")
    st.markdown(
        "La herramienta te propone acciones de gestión derivadas **solo** de este análisis. "
        "El LLM (si hay API) redacta la propuesta a partir del resultado del motor; sin LLM "
        "se usa una plantilla determinista."
    )
    if "proximos_pasos" not in st.session_state:
        if st.button("Generar propuesta de próximos pasos", type="primary", key="btn_pasos"):
            prop = agente.proponer_proximos_pasos(ev, cambio)
            st.session_state["proximos_pasos"] = prop
            st.rerun()
    prop = st.session_state.get("proximos_pasos")
    if prop:
        origen = "🤖 LLM" if prop["origen"] == "llm" else "🔤 plantilla determinista"
        for i, paso in enumerate(prop["pasos"], 1):
            st.markdown(f"{i}. {paso}")
        st.caption(f"Propuesta generada por {origen} a partir de la evaluación del motor.")

    st.divider()
    c_otro, c_doc = st.columns(2)
    if c_otro.button("↩ Probar otro cambio", key="btn_otro_cierre",
                     help="Vuelve al paso 3 con el mismo corpus procesado"):
        demo["analisis"] = None
        demo["aceptado"] = False
        st.session_state.pop("proximos_pasos", None)
        demo["paso"] = 3
        st.rerun()
    if c_doc.button("↺ Empezar de nuevo (reiniciar)", key="btn_reiniciar_cierre"):
        reiniciar_wizard()
        st.rerun()


# ── Main ─────────────────────────────────────────────────────────────────
bar_superior = st.columns([3, 1], vertical_alignment="center")
with bar_superior[0]:
    st.title("Evaluador de Impacto")
    st.caption("Área 3400 — Flotación · motor de reglas + grafo de gobernanza documental")
with bar_superior[1]:
    st.markdown(
        "<div style='text-align:right'>"
        "<span style='font-size:2rem'>👤</span><br>"
        "<b>Gestor de proyecto</b><br>"
        "<span style='color:#888'>contrato C-01 · confirma impacto con especialistas</span>"
        "</div>",
        unsafe_allow_html=True,
    )

with st.sidebar:
    st.title("Evaluador de Impacto")
    st.caption("Área 3400 — Flotación")
    st.divider()

    demo = estado_wizard()
    paso = demo["paso"]
    st.markdown("**Recorrido guiado**")
    st.progress(paso / len(PASOS), text=f"Paso {paso} de {len(PASOS)}")
    for idx, (num, nombre) in enumerate(PASOS):
        if idx < paso - 1:
            etiqueta = f"✓ {num} · {nombre}"
        elif idx == paso - 1:
            etiqueta = f"▶ {num} · {nombre}"
        else:
            etiqueta = f"{num} · {nombre}"
        if st.button(
            etiqueta, key=f"nav_{idx}",
            type="primary" if idx == paso - 1 else "secondary",
            use_container_width=True,
        ):
            demo["paso"] = idx + 1
            st.rerun()

    st.divider()
    if st.button("Reiniciar demo", type="secondary", key="btn_reiniciar",
                 help="Vuelve al paso 1 con estado limpio (análisis y traducciones eliminados)."):
        reiniciar_wizard()
        st.rerun()

    st.divider()
    registro = cargar_registro()
    st.caption(f"{len(registro)} documentos · {registro['contrato'].nunique()} contratos")
    from src.semantica import _leer_cache_info
    info_emb = _leer_cache_info()
    modo_emb = "API" if info_emb["modelo"] not in ("tfidf", None) else "TF-IDF offline"
    st.caption(f"Embeddings: {modo_emb}" + (f" · {info_emb['n']} vectores precomputados" if modo_emb == "API" else " (sin API)"))
    st.caption(f"Agente LLM: " + (f"{agente.modelo_llm()}" if agente.hay_llm() else "offline (parser)"))

# ── Contenido del paso actual ───────────────────────────────────────────
_paso_actual = demo["paso"]
if _paso_actual == 1:
    paso_1_verificar_base()
elif _paso_actual == 2:
    paso_2_procesar_corpus()
elif _paso_actual == 3:
    paso_3_definir_cambio()
elif _paso_actual == 4:
    paso_4_analisis()
else:
    paso_5_cierre()

# ── Navegación Anterior / Siguiente ─────────────────────────────────────
_c_nav = st.columns([1, 2, 1])
with _c_nav[0]:
    if paso > 1:
        if st.button("← Anterior", key="btn_anterior"):
            demo["paso"] = paso - 1
            st.rerun()
with _c_nav[2]:
    if paso < len(PASOS):
        if st.button("Siguiente →", type="primary", key="btn_siguiente"):
            demo["paso"] = paso + 1
            st.rerun()