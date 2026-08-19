# -*- coding: utf-8 -*-
"""Helpers compartidos de UI para `wizard.py` (recorrido en 5 pasos).

Concentra lo que la app reutiliza del render y del backend sin tocar el camino
crítico: carga cacheada de artefactos, métricas contra ground truth, constantes
de color/nomenclatura y el motor de evaluación. La lógica determinista sigue
viviendo en `src/*`.
"""
from __future__ import annotations

import json
import os
import sys

from typing import Optional

import pandas as pd
import streamlit as st
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=True)

from src.extraccion import cargar_diccionario as _extraccion_dicc  # noqa: E402
from src.extraccion import extraer_fichas_corpus  # noqa: E402
from src.grafo import GrafoGobernanza  # noqa: E402
from src.modelos import Ficha  # noqa: E402
from src.motor import (  # noqa: E402
    Motor,
    cargar_cambio,
    cargar_dominios,
    cargar_reglas_curadas,
)
from src.semantica import _leer_cache_info, buscar_semantica_impl  # noqa: E402
from src import agente  # noqa: E402

def _cargar_cambios() -> list:
    cambios_dir = os.path.join(ROOT, "corpus", "cambios")
    return sorted(
        os.path.splitext(n)[0] for n in os.listdir(cambios_dir) if n.endswith(".yaml")
    )


CAMBIOS = _cargar_cambios()


# ── Carga de artefactos (caché determinista) ─────────────────────────────
@st.cache_resource
def cargar_fichas(extraccion_vivo: bool = False) -> dict:
    """Carga fichas: caché determinista en data/fichas.json o extracción en vivo."""
    if extraccion_vivo:
        return extraer_fichas_corpus()
    ruta = os.path.join(ROOT, "data", "fichas.json")
    if not os.path.exists(ruta):
        return extraer_fichas_corpus()
    with open(ruta, encoding="utf-8") as f:
        return {num: Ficha.from_dict(d) for num, d in json.load(f).items()}


@st.cache_resource
def cargar_grafo(extraccion_vivo: bool = False):
    if extraccion_vivo:
        g = GrafoGobernanza()
        g.construir(cargar_fichas(True))
        return g
    return GrafoGobernanza.cargar()


@st.cache_resource
def cargar_registro():
    return pd.read_csv(os.path.join(ROOT, "corpus", "registro.csv"))


@st.cache_resource
def cargar_ground_truth():
    return pd.read_csv(os.path.join(ROOT, "corpus", "ground_truth.csv"))


@st.cache_resource
def cargar_diccionario():
    with open(os.path.join(ROOT, "config", "diccionario_parametros.yaml"), encoding="utf-8") as f:
        return {p["codigo"]: p for p in yaml.safe_load(f)}


def corpus_precomputado() -> bool:
    """True si la línea base (fichas + grafo) ya está disponible en data/."""
    return os.path.exists(os.path.join(ROOT, "data", "fichas.json")) and \
        os.path.exists(os.path.join(ROOT, "data", "grafo.json"))


# ── Motor y procesamiento ────────────────────────────────────────────────
def evaluar_motor(change_id: str, extraccion_vivo: bool = False, reglas: Optional[list] = None):
    fichas = cargar_fichas(extraccion_vivo)
    grafo = cargar_grafo(extraccion_vivo)
    cambio = cargar_cambio(change_id)
    return Motor(fichas, grafo, reglas if reglas is not None else cargar_reglas_curadas()).evaluar(cambio)


def evaluar_cambio(cambio, extraccion_vivo: bool = False, reglas: Optional[list] = None):
    """Evalúa un Cambio arbitrario (p. ej. creado por el agente NL) con el motor."""
    fichas = cargar_fichas(extraccion_vivo)
    grafo = cargar_grafo(extraccion_vivo)
    return Motor(fichas, grafo, reglas if reglas is not None else cargar_reglas_curadas()).evaluar(cambio)


def procesar_corpus(diccionario: Optional[dict] = None, usar_api: bool = True) -> str:
    """Procesa los documentos crudos con el diccionario dado (o el catálogo) y
    genera los artefactos: fichas.json, grafo.json y embeddings (OpenAI si hay
    clave, TF-IDF si no).

    Devuelve un resumen. Es el mismo flujo que `app.procesar_documentos`.
    """
    diccionario = diccionario or _extraccion_dicc()
    fichas = extraer_fichas_corpus(diccionario=diccionario)
    data_dir = os.path.join(ROOT, "data")
    os.makedirs(data_dir, exist_ok=True)
    with open(os.path.join(data_dir, "fichas.json"), "w", encoding="utf-8") as f:
        json.dump({num: ficha.to_dict() for num, ficha in fichas.items()}, f, ensure_ascii=False, indent=2)
    grafo = GrafoGobernanza()
    grafo.construir(fichas)
    grafo.guardar()
    for cid in CAMBIOS:
        buscar_semantica_impl(cid, top_k=8, usar_api=usar_api)
    st.cache_resource.clear()
    info_emb = _leer_cache_info()
    resumen = (
        f"fichas: {len(fichas)} · "
        f"grafo: {grafo.grafo.number_of_nodes()} nodos, {grafo.grafo.number_of_edges()} aristas · "
        f"embeddings: {info_emb['n']} vectores ({info_emb['modelo']})"
    )
    return resumen


# ── Métricas contra ground truth ─────────────────────────────────────────
def metricas_metodo(change_id: str, docs) -> dict:
    """Recall/precisión/confusiones de una lista de documentos contra el GT.

    Si el cambio no tiene filas de ground truth (p. ej. un cambio propio creado
    en la app), devuelve recall/precisión None y conjuntos vacíos.
    """
    gt = cargar_ground_truth()
    gt = gt[(gt["change_id"] == change_id) & (gt["estado_esperado"].isin(["DENTRO", "REVISAR"]))]
    relevantes = set(gt["doc_number"])
    conjunto = set(docs)
    tp = sorted(conjunto & relevantes)
    fp = sorted(conjunto - relevantes)
    perdidos = sorted(relevantes - conjunto)
    recall = len(tp) / len(relevantes) if relevantes else None
    precision = len(tp) / len(conjunto) if conjunto else None
    return {"tp": tp, "fp": fp, "perdidos": perdidos, "recall": recall, "precision": precision}


# ── Constantes de render ─────────────────────────────────────────────────
COLORES = {"DENTRO": "green", "REVISAR": "orange", "FUERA": "red"}
TAXONOMIA = yaml.safe_load(open(os.path.join(ROOT, "config", "taxonomia.yaml"), encoding="utf-8"))
COLOR_ESP = {
    "EST": "#2E86AB", "CIV": "#A23B72", "GEO": "#7A8450", "PIP": "#E09F3E",
    "MEC": "#9C6B30", "PRO": "#5D576B", "AMB": "#3B8EA5",
    "ELE": "#8E44AD", "HID": "#1ABC9C",
}
COLOR_DOMINIO = {
    "estructural": "#C0392B",
    "geotecnico": "#7D6608",
    "materiales": "#1F618D",
    "capacidad": "#117864",
    "procesos": "#D35400",
    "mecanica": "#2C3E50",
    "piping": "#B7950B",
    "ambiental": "#27AE60",
    "electrico": "#8E44AD",
    "hidraulico": "#1ABC9C",
}
COLOR_NORMA = "#95A5A6"
COLOR_ARISTA = {
    "REFERENCIA": "#7F8C8D",
    "DEFINE": "#C0392B",
    "USA": "#27AE60",
    "CONTIENE": "#8E44AD",
}

ESTADOS_EXPLICACION = {
    "DENTRO": "Documento **confirmado como impactado**: el cambio lo afecta y debe "
              "revisarse/actualizarse.",
    "REVISAR": "Documento **candidato a revisión**: el cambio podría afectarlo; "
               "un experto de la especialidad debe confirmar el alcance.",
    "FUERA": "Documento **sin impacto**: el motor no encontró relación con el cambio. "
             "Queda excluido con una razón registrada (auditable).",
}


def badge(estado: str) -> str:
    return {"DENTRO": ":green[**DENTRO**]", "REVISAR": ":orange[**REVISAR**]", "FUERA": ":red[**FUERA**]"}[estado]


def arista_color(especialidad: str) -> str:
    return COLOR_ESP.get(especialidad, "#888888")


def ruta_horizontal(ruta: list) -> str:
    if not ruta:
        return "—"
    return " → ".join(f"`{r}`" for r in ruta)


def nivel_impacto(ev) -> tuple[str, str, float]:
    """Nivel de impacto global: ALTO/MEDIO/BAJO según el % de documentos afectados."""
    total = len(ev.resultados)
    impactados = sum(1 for r in ev.resultados if r.estado in ("DENTRO", "REVISAR"))
    pct = impactados / total if total else 0.0
    if pct >= 0.6:
        return "ALTO", "#C0392B", pct
    if pct >= 0.3:
        return "MEDIO", "#E67E22", pct
    return "BAJO", "#27AE60", pct


def nombre_regla(regla_id: str, ev) -> str:
    """Nombre humano de una regla, desde el catálogo aplicado."""
    if regla_id in ("—", ""):
        return ""
    for r in ev.reglas_aplicadas:
        if r["id"] == regla_id:
            return r.get("nombre", regla_id)
    return regla_id


# ── Zoom sobre el grafo nativo (JS inline via st.html) ────────────────────
def _html_zoom_grafo() -> str:
    """HTML+JS que agrega botones de zoom +/−/1:1, rueda y pan sobre el SVG del
    `st.graphviz_chart` nativo (mismo documento, sin iframe). Conserva el layout
    original de graphviz; el zoom nativo de Streamlit viene desactivado.
    """
    return """<script>
(function () {
  var INTENTOS_MAX = 60, intentos = 0;
  function chartLocal() {
    var dialog = document.querySelector('[data-testid="stDialog"]');
    var scope = dialog || document;
    return scope.querySelector('[data-testid="stGraphVizChart"]');
  }
  function init() {
    var chart = chartLocal();
    if (!chart) { if (++intentos < INTENTOS_MAX) setTimeout(init, 120); return; }
    var svg = chart.querySelector('svg');
    if (!svg) { if (++intentos < INTENTOS_MAX) setTimeout(init, 120); return; }
    if (svg.__zoomListo) return;
    svg.__zoomListo = true;
    chart.style.position = 'relative';
    chart.style.overflow = 'hidden';
    svg.style.transformOrigin = '0 0';
    var escala = 1, tx = 0, ty = 0;
    function aplicar() { svg.style.transform = 'translate(' + tx + 'px, ' + ty + 'px) scale(' + escala + ')'; }
    function zoomCentrado(f) {
      var r = chart.getBoundingClientRect();
      var cx = r.width / 2, cy = r.height / 2;
      var ne = Math.max(0.1, Math.min(8, escala * f));
      var k = ne / escala;
      tx = cx - (cx - tx) * k;
      ty = cy - (cy - ty) * k;
      escala = ne;
      aplicar();
    }
    function reset() { escala = 1; tx = 0; ty = 0; aplicar(); }
    var barra = document.createElement('div');
    barra.style.cssText = 'position:absolute;top:8px;right:8px;z-index:30;display:flex;gap:6px;background:rgba(255,255,255,.92);padding:6px;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,.2);';
    [['+', 'Acercar', function () { zoomCentrado(1.25); }],
     ['-', 'Alejar', function () { zoomCentrado(0.8); }],
     ['1:1', 'Restablecer', reset]].forEach(function (b) {
      var btn = document.createElement('button');
      btn.textContent = b[0];
      btn.title = b[1];
      btn.style.cssText = 'width:32px;height:32px;border:1px solid #ccc;border-radius:6px;background:#fff;font-size:16px;cursor:pointer;';
      btn.onclick = b[2];
      barra.appendChild(btn);
    });
    chart.appendChild(barra);
    chart.addEventListener('wheel', function (e) { e.preventDefault(); zoomCentrado(e.deltaY < 0 ? 1.1 : 0.9); }, { passive: false });
    var arrastre = false, ix = 0, iy = 0;
    chart.addEventListener('mousedown', function (e) { if (e.target.closest('button')) return; arrastre = true; ix = e.clientX - tx; iy = e.clientY - ty; svg.style.cursor = 'grabbing'; });
    window.addEventListener('mousemove', function (e) { if (!arrastre) return; tx = e.clientX - ix; ty = e.clientY - iy; aplicar(); });
    window.addEventListener('mouseup', function () { arrastre = false; svg.style.cursor = 'grab'; });
    svg.style.cursor = 'grab';
    aplicar();
  }
  setTimeout(init, 60);
})();
</script>"""


# ── Grafo en DOT ─────────────────────────────────────────────────────────
def dot_grafo(completo: bool = True) -> str:
    """Genera el DOT del grafo de gobernanza.

    - completo=True:  documentos + parámetros + normas con aristas etiquetadas
      (la vista de ingesta).
    - completo=False: solo documentos y sus referencias (vista simplificada).
    """
    grafo = cargar_grafo()
    registro = cargar_registro().set_index("doc_number")
    diccionario = cargar_diccionario()

    lineas = ["digraph G {", "  rankdir=LR;", "  nodesep=0.35;", "  ranksep=0.5;"]
    for n, datos in grafo.grafo.nodes(data=True):
        tipo = datos.get("tipo")
        if tipo == "documento":
            num = datos["doc_number"]
            esp = registro.loc[num, "especialidad"] if num in registro.index else "?"
            tipo_doc = TAXONOMIA["tipos"].get(registro.loc[num, "tipo"], "") if num in registro.index else ""
            fill = COLOR_ESP.get(esp, "#eeeeee")
            lineas.append(
                f'  "{n}" [label="{num}\\n{esp} · {tipo_doc}", shape=box, '
                f'style="rounded,filled", fillcolor="{fill}", fontcolor="white", fontsize=11];'
            )
        elif tipo == "parametro" and completo:
            codigo = datos["codigo"]
            p = diccionario.get(codigo, {})
            nombre = p.get("nombre", codigo)
            dominio = p.get("dominio", "otro")
            fill = COLOR_DOMINIO.get(dominio, "#666666")
            lineas.append(
                f'  "{n}" [label="{codigo}\\n{nombre}", shape=ellipse, style=filled, '
                f'fillcolor="{fill}", fontcolor="white", fontsize=10];'
            )
        elif tipo == "norma" and completo:
            codigo = datos["codigo"]
            lineas.append(
                f'  "{n}" [label="{codigo}", shape=hexagon, style=filled, '
                f'fillcolor="{COLOR_NORMA}", fontcolor="white", fontsize=10];'
            )
    for u, v, d in grafo.grafo.edges(data=True):
        tipo = d.get("tipo")
        if not completo and not (u.startswith("doc:") and v.startswith("doc:")):
            continue
        color = COLOR_ARISTA.get(tipo, "#444444")
        etiqueta = "" if tipo == "REFERENCIA" and not completo else tipo
        lineas.append(
            f'  "{u}" -> "{v}" [label="{etiqueta}", color="{color}", '
            f'fontcolor="{color}", fontsize=9, penwidth=1.3];'
        )
    lineas.append("}")
    return "\n".join(lineas)


def leyenda_grafo() -> None:
    """Leyenda que explica los nodos y aristas del grafo de ingesta."""
    with st.expander("Leyenda: cómo leer el grafo de gobernanza", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Nodos**")
            st.markdown(
                "| Símbolo | Significado | Color |\n"
                "|---|---|---|\n"
                "| ▢ **DOC** | Documento de ingeniería | por especialidad |\n"
                "| ◯ **PARAM** | Parámetro de diseño (del diccionario) | por dominio |\n"
                "| ⬡ **NORMA** | Norma técnica citada | gris |\n"
            )
        with c2:
            st.markdown("**Aristas (relaciones extraídas)**")
            st.markdown(
                f"| Tipo | Color | Significado |\n"
                f"|---|---|---|\n"
                f"| **REFERENCIA** | {COLOR_ARISTA['REFERENCIA']} | documento cita a otro documento |\n"
                f"| **DEFINE** | {COLOR_ARISTA['DEFINE']} | documento fija el valor del parámetro |\n"
                f"| **USA** | {COLOR_ARISTA['USA']} | documento utiliza el parámetro |\n"
                f"| **CONTIENE** | {COLOR_ARISTA['CONTIENE']} | documento cita una norma |\n"
            )
        st.markdown(
            "La extracción determinista crea este grafo a partir de los textos: cada documento se lee, "
            "se reconoce qué parámetros **define o usa**, qué normas **cita** y qué documentos **referencia**. "
            "La propagación del impacto fluye de la raíz (parámetro/norma → CRD) hacia las hojas (los "
            "documentos que la referencian), hasta 4 saltos."
        )


# ── Render de resultados ─────────────────────────────────────────────────
def render_tabla_resultados(ev) -> None:
    registro = cargar_registro().set_index("doc_number")
    filas = []
    for r in sorted(ev.resultados, key=lambda r: (r.estado != "DENTRO", r.doc_number)):
        if r.doc_number not in registro.index:
            continue
        filas.append({
            "Documento": r.doc_number,
            "Especialidad": registro.loc[r.doc_number, "especialidad"],
            "Contrato": registro.loc[r.doc_number, "contrato"],
            "Estado": r.estado,
            "Regla": r.regla,
            "Grado": r.grado,
            "Confianza": f"{r.confianza:.2f}",
            "Interfaz": "⚑" if r.notificacion_interfaz else "",
        })
    st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)


def render_narrativa(r) -> None:
    """Bloque 'En palabras simples': LLM si hay API, plantilla determinista si no."""
    narrativa = agente.explicar_detalle_narrativo(r)
    st.markdown(
        "#### En palabras simples\n"
        f"📝 {narrativa}"
    )
    if agente.hay_llm():
        st.caption("Narrativa generada por el LLM a partir de la evidencia del motor (no decide resultados).")
    else:
        st.caption("Narrativa por plantilla determinista (sin LLM). El motor sigue siendo la fuente de verdad.")


def explicar_detalle(r, ev, registro) -> None:
    """Narrativa por documento: por qué se detecta o descarta el impacto."""
    fila = registro.loc[r.doc_number]
    st.subheader(f"{r.doc_number} — {badge(r.estado)}")
    st.caption(f"{TAXONOMIA['tipos'].get(fila['tipo'], fila['tipo'])} · {fila['especialidad']} · "
               f"área {fila['area']} · contrato {fila['contrato']} · {fila['doc_title']}")

    if r.estado == "FUERA":
        st.markdown(
            "**¿Qué significa?** " + ESTADOS_EXPLICACION["FUERA"]
        )
        st.markdown(
            f"**Razón de exclusión (registrada):**\n\n"
            f"> {r.evidencia}"
        )
        if r.sin_huella_textual:
            st.markdown("_Sin huella textual ni relación de referencia con el cambio._")
        render_narrativa(r)
        return

    st.markdown("**¿Qué significa?** " + ESTADOS_EXPLICACION[r.estado])

    nombre = nombre_regla(r.regla, ev)
    autor = ""
    for x in ev.reglas_aplicadas:
        if x["id"] == r.regla:
            autor = x.get("autor", "")
    origen = f" ({autor})" if autor else ""
    st.markdown(
        f"**¿Por qué se detectó?** El motor lo marcó con la regla "
        f"**`{r.regla}` — {nombre}**{origen}."
    )

    if r.evidencia:
        st.markdown(f"**Evidencia concreta:**\n\n> {r.evidencia}")
    if r.seccion_evidencia:
        st.markdown(f"**Sección del documento:** `{r.seccion_evidencia}`")
    if r.ruta and len(r.ruta) > 1:
        st.markdown(f"**Cadena de propagación (trazabilidad):** {ruta_horizontal(r.ruta)}")
    elif r.ruta:
        st.markdown(f"**Ruta:** `{r.ruta[0]}` (afectado directamente por el cambio)")

    st.markdown(
        f"**Confianza del motor:** {r.confianza:.0%} · **grado de impacto:** {r.grado} de 4"
    )
    if r.sin_huella_textual:
        st.markdown(
            "> 🔍 **Clave:** este documento **no menciona** el parámetro en su texto. "
            "Fue identificado por **herencia**: otro documento que sí lo menciona lo "
            "referencia en la cadena de gobernanza. Una búsqueda por palabra clave no "
            "lo habría encontrado."
        )
    if r.notificacion_interfaz:
        st.markdown(
            f"> ⚑ **Interfaz:** el documento pertenece al contrato **{r.contrato}**, "
            "distinto del alcance declarado. Se genera una **notificación de interfaz** "
            "hacia ese contrato."
        )

    render_narrativa(r)


def mostrar_diccionario(dicc_parametros: Optional[dict] = None) -> None:
    """Tabla del diccionario de parámetros (catálogo o diccionario generado)."""
    dicc = dicc_parametros or _extraccion_dicc()
    filas = []
    for p in dicc.values():
        sinonimos = p.sinonimos if hasattr(p, "sinonimos") else p.get("sinonimos", [])
        nombre = p.nombre if hasattr(p, "nombre") else p.get("nombre", "")
        dominio = p.dominio if hasattr(p, "dominio") else p.get("dominio", "")
        unidad = p.unidad if hasattr(p, "unidad") else p.get("unidad", "")
        codigo = p.codigo if hasattr(p, "codigo") else p.get("codigo", "")
        filas.append({"Código": codigo, "Nombre": nombre, "Dominio": dominio,
                      "Unidad": unidad, "Sinónimos": ", ".join(sinonimos)})
    st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)
    st.caption(
        f"Fuente: {'diccionario generado del corpus' if dicc_parametros else 'config/diccionario_parametros.yaml'} · "
        f"{len(filas)} parámetros · dominios: {', '.join(sorted(cargar_dominios().keys()))}"
    )


def tarjeta_cambio(cambio_id: str) -> None:
    """Tarjeta de un cambio de prueba: delta + alcance declarado (semilla)."""
    cambio = cargar_cambio(cambio_id)
    alc = cambio.alcance_declarado
    st.markdown(
        f"### {cambio.titulo}\n\n"
        f"**Gatillo:** {cambio.gatillo} · **Magnitud:** {cambio.magnitud_cualitativa} · "
        f"**Declarado por:** {cambio.declarado_por}"
    )
    st.markdown("**Delta de parámetros (lo único que cambia):**")
    for p in cambio.delta.get("parametros", []):
        flecha = {"aumenta": "↑", "disminuye": "↓"}.get(p.get("direccion", ""), "→")
        mag = p.get("magnitud_relativa", "")
        suf = f" {mag}" if mag else ""
        st.markdown(f"- **`{p['codigo']}`** — {p.get('nombre_local', p['codigo'])} {flecha}{suf}")
    for n in cambio.delta.get("normas", []):
        st.markdown(
            f"- **Norma `{n['codigo']}`**: `{n.get('version_anterior', '')}` → `{n.get('version_nueva', '')}`"
        )
    st.markdown(
        f"⚠ **Alcance declarado (semilla, nunca filtro):** área {', '.join(alc.get('areas', []))}, "
        f"contrato {', '.join(alc.get('contratos', []))} · confianza *{alc.get('confianza_alcance', '')}*"
    )


def mostrar_metodo(change_id: str, docs, etiqueta: str) -> None:
    """Métricas y listado de un método de búsqueda contra el ground truth."""
    m = metricas_metodo(change_id, docs)
    st.markdown(f"#### {etiqueta} — {len(docs)} documento(s)")
    st.write("`" + "`, `".join(sorted(docs)) + "`")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Recall", f"{m['recall']:.0%}" if m["recall"] is not None else "n/d")
    c2.metric("Precisión", f"{m['precision']:.0%}" if m["precision"] is not None else "n/d")
    c3.metric("No ve (relevantes que escapan)", len(m["perdidos"]))
    c4.metric("Falsos positivos", len(m["fp"]))
    if m["fp"]:
        st.caption("Falsos positivos (mencionan la palabra pero NO están afectados): "
                   + ", ".join(f"`{d}`" for d in m["fp"]))
    if m["perdidos"]:
        st.caption("No ve (impactados que escapan al texto): "
                   + ", ".join(f"`{d}`" for d in m["perdidos"]))


def explicar_perdida(num: str, row_gt, fichas, ev, parametros_delta) -> str:
    """Explica por qué un método no ve un documento relevante."""
    partes = []
    ficha = fichas.get(num)
    menciona = False
    if ficha:
        for p in ficha.parametros_definidos + ficha.parametros_usados:
            if p["codigo"] in parametros_delta:
                menciona = True
                break
    if not menciona:
        partes.append("no contiene los términos del cambio en su texto")
    if row_gt.get("razon"):
        partes.append(f"detalle: {row_gt['razon']}")
    if not partes:
        partes.append("no coincide con los términos de la consulta")
    texto = "; ".join(partes)
    if ev is not None:
        r = next((x for x in ev.resultados if x.doc_number == num), None)
        if r is not None and r.sin_huella_textual:
            texto += ". El motor lo alcanza por **herencia en el grafo** (referencias), no por texto"
    return texto