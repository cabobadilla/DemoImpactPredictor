# -*- coding: utf-8 -*-
"""Agente de consulta: lenguaje natural → corpus y motor.

Dos capacidades, con nucleo determinista y envoltura LLM opcional:

1. ``traducir_cambio``: convierte una descripcion en lenguaje natural de un
   cambio de diseno en un ``Cambio`` estructurado, validado contra el
   diccionario de parametros y las normas conocidas. Usa un LLM (Anthropic)
   si hay API key; si no, cae a un parser determinista por sinonimos.

2. ``consultar``: responde preguntas sobre el corpus (p. ej. "que documentos
   se refieren a la estructura de la concentradora?") recuperando documentos
   por el grafo + similitud y generando una respuesta con citas. Sin LLM,
   genera una respuesta plantilla determinista con la lista recuperada.

Regla de oro: el LLM es interfaz y traductor, NUNCA decide impacto. Cada
codigo que emite se valida contra el catalogo; lo desconocido se descarta y
se reporta como ``no_reconocidos``. El motor de reglas + grafo queda intacto
y determinista.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import date
from typing import Dict, List, Optional

import yaml

from src.extraccion import cargar_diccionario
from src.modelos import Cambio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ── Configuracion del LLM ─────────────────────────────────────────────────
MODELO_DEFECTO = "claude-sonnet-4-5"

RE_NORMA = re.compile(
    r"(NCh\s?\d+(?::\d{4})?|ISO\s?\d+[-\d]*|ASME\s?B31\.\d|AISC\s?\d+[-\d]*"
    r"|ASTM\s?D\d+|AWS\s?D1\.\d|ACI\s?\d+[-\d]*)"
)
def _cargar_areas() -> set:
    with open(os.path.join(ROOT, "config", "taxonomia.yaml"), encoding="utf-8") as f:
        return set(yaml.safe_load(f)["areas"])


AREAS_CONOCIDAS = _cargar_areas()
CONTRATOS_CONOCIDOS = {"C-01", "C-02"}


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()


def hay_llm() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def modelo_llm() -> str:
    return os.environ.get("ANTHROPIC_MODEL", MODELO_DEFECTO)


def _normas_conocidas() -> set:
    """Normas presentes en las fichas del corpus (catalogo real, no inventado).

    Se normaliza el codigo quitando la version ("NCh2369:2003" -> "NCh2369")
    para que coincida con la forma usada en los deltas de cambio.
    """
    normas = set()
    docs_dir = os.path.join(ROOT, "corpus", "docs")
    if not os.path.isdir(docs_dir):
        return normas
    for archivo in os.listdir(docs_dir):
        if not archivo.endswith(".md"):
            continue
        with open(os.path.join(docs_dir, archivo), encoding="utf-8") as f:
            for m in RE_NORMA.finditer(f.read()):
                normas.add(_normalizar_codigo_norma(m.group(1)))
    return normas


def _normalizar_codigo_norma(codigo: str) -> str:
    """'NCh2369:2003' -> 'NCh2369'; 'ASMEB31.3' -> 'ASMEB31.3'."""
    codigo = codigo.replace(" ", "").strip().rstrip(".,;")
    return re.sub(r"[:.]\d{4}$", "", codigo)


# ── 1. Parser determinista (sin LLM) ──────────────────────────────────────
def _parser_determinista(texto: str) -> dict:
    """Extrae parametros/normas/areas/contratos por coincidencia de catalogo.

    Solo devuelve codigos que existen en el diccionario o en las normas del
    corpus: nunca inventa.
    """
    norm = _normalizar(texto)
    diccionario = cargar_diccionario()

    parametros = []
    for cod, p in diccionario.items():
        sinonimos = set(p.sinonimos + [p.nombre])
        for sin in sorted(sinonimos, key=len, reverse=True):
            if len(sin) == 1:
                continue
            if _normalizar(sin) in norm:
                parametros.append(cod)
                break

    normas = []
    for m in RE_NORMA.finditer(texto):
        normas.append(_normalizar_codigo_norma(m.group(1)))

    areas = [a for a in sorted(AREAS_CONOCIDAS) if a in texto]
    contratos = [c for c in sorted(CONTRATOS_CONOCIDOS) if c in texto]

    direcciones = {}
    for p in parametros:
        for sin in diccionario[p].sinonimos + [diccionario[p].nombre]:
            s = _normalizar(sin)
            if len(s) == 1:
                continue
            idx = norm.find(s)
            if idx == -1:
                continue
            contexto = norm[max(0, idx - 40):idx + len(s) + 40]
            if any(w in contexto for w in ("aumenta", "sube", "incrementa", "aumento", "mayor")):
                direcciones[p] = "aumenta"
            elif any(w in contexto for w in ("disminuye", "baja", "reduce", "menor", "disminucion")):
                direcciones[p] = "disminuye"
            break

    return {
        "parametros": parametros,
        "normas": normas,
        "areas": areas,
        "contratos": contratos,
        "direcciones": direcciones,
    }


# ── 2. Validacion de la emision del LLM ───────────────────────────────────
def _validar_emision(emision: dict) -> tuple[dict, list]:
    """Valida cada codigo emitido por el LLM contra el catalogo real.

    Devuelve (emision_limpia, no_reconocidos). Solo sobreviven codigos que
    existen en el diccionario / normas / areas / contratos conocidos.
    """
    diccionario = cargar_diccionario()
    normas = _normas_conocidas()
    no_reconocidos = []

    parametros = []
    for p in emision.get("parametros", []):
        cod = p.get("codigo", "") if isinstance(p, dict) else str(p)
        if cod in diccionario:
            parametros.append(cod)
        else:
            no_reconocidos.append(cod)

    normas_ok = []
    for n in emision.get("normas", []):
        cod = n.get("codigo", "") if isinstance(n, dict) else str(n)
        cod = _normalizar_codigo_norma(cod)
        if cod in normas:
            normas_ok.append(cod)
        else:
            no_reconocidos.append(cod)

    areas = [a for a in emision.get("areas", []) if a in AREAS_CONOCIDAS]
    no_reconocidos += [a for a in emision.get("areas", []) if a not in AREAS_CONOCIDAS]

    contratos = [c for c in emision.get("contratos", []) if c in CONTRATOS_CONOCIDOS]
    no_reconocidos += [c for c in emision.get("contratos", []) if c not in CONTRATOS_CONOCIDOS]

    return {
        "parametros": parametros,
        "normas": normas_ok,
        "areas": areas,
        "contratos": contratos,
        "direcciones": {p["codigo"]: p.get("direccion") for p in emision.get("parametros", [])
                        if isinstance(p, dict) and p.get("codigo") in diccionario},
    }, no_reconocidos


def _catalogo_para_llm() -> str:
    """Catalogo de parametros + normas para que el LLM elija codigos exactos."""
    diccionario = cargar_diccionario()
    lineas = ["PARAMETROS DISPONIBLES (codigo: nombre | sinonimos):"]
    for cod, p in diccionario.items():
        sinonimos = ", ".join(p.sinonimos) if p.sinonimos else "(sin sinonimos)"
        lineas.append(f"- {cod}: {p.nombre} [{p.dominio}] | sinonimos: {sinonimos}")
    lineas.append("")
    lineas.append("NORMAS CONOCIDAS EN EL CORPUS: " + ", ".join(sorted(_normas_conocidas())))
    lineas.append("AREAS: " + ", ".join(sorted(AREAS_CONOCIDAS)))
    lineas.append("CONTRATOS: " + ", ".join(sorted(CONTRATOS_CONOCIDOS)))
    return "\n".join(lineas)


def _construir_cambio(parsed: dict, origen: str, no_reconocidos: list) -> dict:
    """Arma un Cambio desde la estructura validada."""
    parametros = []
    for cod in parsed["parametros"]:
        parametros.append({
            "codigo": cod,
            "nombre_local": cargar_diccionario()[cod].nombre,
            "direccion": parsed.get("direcciones", {}).get(cod, ""),
        })
    delta = {"parametros": parametros, "normas": [{"codigo": n} for n in parsed["normas"]]}
    alcance = {
        "areas": parsed["areas"] or ["3400"],
        "contratos": parsed["contratos"] or ["C-01"],
        "confianza_alcance": "parcial" if origen == "llm" else "parcial",
    }
    cambio = Cambio(
        change_id="NL-AGENTE",
        titulo="Cambio declarado por consulta en lenguaje natural",
        gatillo="normativo" if parsed["normas"] else "parametros",
        fecha_deteccion=date.today().isoformat(),
        declarado_por="Agente de consulta",
        delta=delta,
        alcance_declarado=alcance,
        magnitud_cualitativa="alta",
    )
    return {
        "cambio": cambio,
        "origen": origen,
        "no_reconocidos": no_reconocidos,
        "parsed": parsed,
    }


def traducir_cambio(texto: str, cliente_llm=None) -> dict:
    """Traduce una descripcion NL de un cambio a un Cambio validado.

    - Si hay cliente o API key: pide al LLM la estructura JSON, la valida y
      construye el Cambio. Lo que el LLM no pudo reconocer queda en
      ``no_reconocidos``.
    - Si no hay LLM: parser determinista por sinonimos.
    """
    if cliente_llm is None and hay_llm():
        try:
            import anthropic

            cliente_llm = anthropic.Anthropic()
        except Exception:
            cliente_llm = None

    no_rec_llm: list = []
    if cliente_llm is not None:
        try:
            emision = _llm_emision_cambio(texto, cliente_llm)
            if emision:
                limpia, no_rec_llm = _validar_emision(emision)
                if limpia["parametros"] or limpia["normas"]:
                    return _construir_cambio(limpia, "llm", no_rec_llm)
        except Exception:
            pass

    parsed = _parser_determinista(texto)
    return _construir_cambio(parsed, "parser", no_rec_llm)


def _llm_emision_cambio(texto: str, cliente_llm) -> Optional[dict]:
    """Pide al LLM la emision JSON estructurada del cambio."""
    system = (
        "Eres un extractor de informacion para un sistema de analisis de impacto de "
        "cambios de diseno en ingenieria. A partir de la descripcion del usuario, "
        "emite SOLO JSON con esta forma exacta:\n"
        '{"parametros": [{"codigo": "...", "nombre_local": "...", "direccion": '
        '"aumenta|disminuye|"}], "normas": [{"codigo": "..."}], "areas": ["..."], '
        '"contratos": ["..."]}\n\n'
        "Usa los codigos EXACTOS del catalogo siguiente. Si un parametro o norma "
        "no existe en el catalogo, NO lo incluyas. No inventes codigos.\n\n"
        + _catalogo_para_llm()
    )
    resp = cliente_llm.messages.create(
        model=modelo_llm(),
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": texto}],
    )
    contenido = "".join(b.text for b in resp.content if b.type == "text")
    try:
        inicio = contenido.find("{")
        fin = contenido.rfind("}")
        if inicio == -1 or fin == -1:
            return None
        return json.loads(contenido[inicio:fin + 1])
    except Exception:
        return None


# ── 3. Consulta sobre el corpus (retrieval + respuesta) ────────────────────
def _buscar_docs_consulta(texto: str) -> list:
    """Recupera documentos relevantes: grafo (parametros/normas) + similitud.

    Devuelve lista de dicts {doc_number, titulo, motivo, score}.
    """
    import pandas as pd

    from src.grafo import GrafoGobernanza

    registro = pd.read_csv(os.path.join(ROOT, "corpus", "registro.csv"))
    fichas = {f: None for f in registro["doc_number"]}
    norm = _normalizar(texto)

    # 1. Documentos que definen/usan parametros o normas mencionadas
    diccionario = cargar_diccionario()
    parametros_mencionados = set()
    for cod, p in diccionario.items():
        if any(_normalizar(s) in norm for s in set(p.sinonimos + [p.nombre]) if len(s) > 1):
            parametros_mencionados.add(cod)

    normas_mencionadas = set()
    for m in RE_NORMA.finditer(texto):
        normas_mencionadas.add(m.group(1).replace(" ", "").strip().rstrip(".,;"))

    try:
        from src.extraccion import extraer_fichas_corpus
        fichas = extraer_fichas_corpus()
    except Exception:
        fichas = {}

    docs_param = set()
    for num, ficha in fichas.items():
        for p in ficha.parametros_definidos + ficha.parametros_usados:
            if p["codigo"] in parametros_mencionados:
                docs_param.add(num)
        for n in ficha.normas_referenciadas:
            if n["codigo"] in normas_mencionadas:
                docs_param.add(num)

    # 2. Expansion por grafo (referencias)
    docs_grafo = set(docs_param)
    try:
        grafo = GrafoGobernanza.cargar()
        for d in list(docs_param):
            docs_grafo.update(grafo.documentos_que_referencian(d))
            docs_grafo.update(grafo.referencias_de(d))
    except Exception:
        pass

    # 3. Similitud semantica (TF-IDF offline, determinista)
    docs_sem = []
    try:
        import pandas as pd

        from src.semantica import _embed

        registro = pd.read_csv(os.path.join(ROOT, "corpus", "registro.csv"))
        textos = []
        for _, row in registro.iterrows():
            archivo = os.path.join(ROOT, "corpus", "docs", row["archivo"])
            with open(archivo, encoding="utf-8") as f:
                textos.append(f.read())
        matriz, _modelo = _embed(textos + [texto], usar_api=False)
        sims = matriz[-1] @ matriz[:-1].T
        top = sims.argsort()[::-1][:8]
        docs_sem = [registro.iloc[i]["doc_number"] for i in top if sims[i] > 0.0]
    except Exception:
        docs_sem = []

    titulos = registro.set_index("doc_number")["doc_title"].to_dict()
    orden = list(docs_param) + [d for d in docs_grafo if d not in docs_param] + \
        [d for d in docs_sem if d not in docs_grafo and d not in docs_param]

    docs = []
    for i, num in enumerate(orden):
        if num not in titulos:
            continue
        if num in docs_param:
            motivo = "menciona parametros/normas del tema"
        elif num in docs_grafo:
            motivo = "relacionado por referencias en el grafo"
        else:
            motivo = "similaridad textual"
        docs.append({"doc_number": num, "titulo": titulos[num], "motivo": motivo, "score": 1.0 / (i + 1)})
    return docs


def _plantilla_consulta(texto: str, docs: list) -> str:
    """Respuesta determinista sin LLM: lista los documentos recuperados."""
    if not docs:
        return (
            f"No encontre documentos del corpus relacionados con «{texto}». "
            "Prueba con otros terminos (por ejemplo: coeficiente sismico, "
            "capacidad de soporte, estructura de la nave de flotacion)."
        )
    lineas = [f"Documentos del corpus relacionados con «{texto}»:", ""]
    for d in docs[:10]:
        lineas.append(f"- **{d['doc_number']}** — {d['titulo']} ({d['motivo']})")
    lineas.append("")
    lineas.append("_Respuesta generada sin LLM (modo offline). Configura una API "
                  "key de Anthropic para una respuesta conversacional con mas detalle._")
    return "\n".join(lineas)


def consultar(texto: str, cliente_llm=None) -> dict:
    """Responde una pregunta sobre el corpus con citas a documentos reales.

    Devuelve {respuesta, citas, origen}. Con LLM: respuesta conversacional
    fundada en los documentos recuperados. Sin LLM: plantilla determinista.
    """
    docs = _buscar_docs_consulta(texto)

    if cliente_llm is None and hay_llm():
        try:
            import anthropic

            cliente_llm = anthropic.Anthropic()
        except Exception:
            cliente_llm = None

    if cliente_llm is not None:
        try:
            respuesta = _llm_respuesta_consulta(texto, docs, cliente_llm)
            return {"respuesta": respuesta, "citas": [d["doc_number"] for d in docs[:6]], "origen": "llm", "docs": docs}
        except Exception:
            pass

    return {
        "respuesta": _plantilla_consulta(texto, docs),
        "citas": [d["doc_number"] for d in docs[:6]],
        "origen": "plantilla",
        "docs": docs,
    }


def _llm_respuesta_consulta(texto: str, docs: list, cliente_llm) -> str:
    contexto = "\n".join(
        f"- {d['doc_number']}: {d['titulo']} (motivo: {d['motivo']})" for d in docs[:10]
    ) or "No hay documentos recuperados."
    system = (
        "Eres un asistente de ingenieria que responde preguntas sobre un corpus de "
        "documentos. Usa SOLO los documentos que se te entregan como contexto y cita "
        "sus codigos (PRJ-...) explicitamente. Si el contexto no responde la pregunta, "
        "dilo con honestidad. Respuesta breve en espanol.\n\nCONTEXTO:\n" + contexto
    )
    resp = cliente_llm.messages.create(
        model=modelo_llm(),
        max_tokens=600,
        system=system,
        messages=[{"role": "user", "content": texto}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


# ── 4. Explicacion narrativa por documento ────────────────────────────────
def _contexto_resultado(r) -> dict:
    """Estructura la evidencia del motor para la narrativa."""
    return {
        "doc_number": r.doc_number,
        "estado": r.estado,
        "regla": r.regla,
        "evidencia": r.evidencia,
        "seccion_evidencia": r.seccion_evidencia,
        "ruta": r.ruta,
        "confianza": r.confianza,
        "grado": r.grado,
        "sin_huella_textual": r.sin_huella_textual,
        "notificacion_interfaz": r.notificacion_interfaz,
        "contrato": r.contrato,
    }


def _plantilla_narrativa(ctx: dict) -> str:
    """Plantilla determinista sin LLM: verbaliza la evidencia del motor."""
    num = ctx["doc_number"]
    if ctx["estado"] == "FUERA":
        return (
            f"El documento **{num}** NO queda impactado por este cambio. "
            f"El motor lo excluyó con razón: {ctx['evidencia'] or 'sin relación con el cambio'}. "
            "Es un caso en que la búsqueda textual podría confundirse (el documento puede "
            "mencionar términos parecidos), pero el motor verifica la relación real: parámetros "
            "definidos/usados, normas citadas y referencias en la cadena de gobernanza."
        )
    causa = ""
    if ctx["sin_huella_textual"]:
        causa = (
            f"El motor lo marcó con la regla **{ctx['regla']}** (propagación por REFERENCIA). "
            "Este documento NO menciona el parámetro en su texto; fue identificado por "
            "herencia: la cadena de referencias del grafo (que se muestra abajo) lo alcanza "
            "desde un documento que sí lo usa. Por eso una búsqueda por palabra clave no lo "
            "encontraría."
        )
    else:
        causa = f"El motor lo marcó con la regla **{ctx['regla']}**: {ctx['evidencia'] or 'regla del catálogo'}."
    ruta = " → ".join(ctx["ruta"]) if ctx["ruta"] else num
    return (
        f"El documento **{num}** queda **{ctx['estado']}** para este cambio. {causa} "
        f"Cadena de propagación: {ruta}. Confianza del motor: {ctx['confianza']:.0%}, "
        f"grado de impacto {ctx['grado']} de 4."
    )


def explicar_detalle_narrativo(r, cliente_llm=None) -> str:
    """Genera una explicación narrativa del resultado del motor.

    El LLM SOLO verbaliza la evidencia estructurada de ``ResultadoDoc``
    (regla, evidencia, ruta, sin-huella, confianza); nunca agrega hechos.
    Sin LLM: plantilla determinista con el mismo contenido.
    """
    ctx = _contexto_resultado(r)

    if cliente_llm is None and hay_llm():
        try:
            import anthropic

            cliente_llm = anthropic.Anthropic()
        except Exception:
            cliente_llm = None

    if cliente_llm is not None:
        try:
            return _llm_explicar_detalle(ctx, cliente_llm)
        except Exception:
            pass

    return _plantilla_narrativa(ctx)


def _llm_explicar_detalle(ctx: dict, cliente_llm) -> str:
    contexto = (
        "Eres un ingeniero senior que explica a un colega, en lenguaje claro y "
        "conciso, POR QUE un documento queda impactado (o no) por un cambio de "
        "diseno. Usa SOLO la evidencia que se te entrega; no inventes parametros, "
        "normas ni documentos. Cita el codigo del documento. Maximo 3 frases.\n\n"
        "EVIDENCIA DEL MOTOR (no editable):\n" + json.dumps(ctx, ensure_ascii=False, indent=2)
    )
    resp = cliente_llm.messages.create(
        model=modelo_llm(),
        max_tokens=300,
        system=contexto,
        messages=[{"role": "user", "content": "Redacta la explicacion narrativa."}],
    )
    return "".join(b.text for b in resp.content if b.type == "text")


# ── 5. Proxima pasos de gestion (cierre del recorrido) ────────────────────
def _contexto_evaluacion(ev, cambio) -> dict:
    """Estructura la evaluacion del motor para proponer pasos de gestion."""
    resumen = ev.resumen()
    impactados = [
        {"doc_number": r.doc_number, "estado": r.estado, "regla": r.regla,
         "contrato": r.contrato, "notificacion_interfaz": r.notificacion_interfaz}
        for r in ev.resultados if r.estado != "FUERA"
    ]
    return {
        "cambio": {"change_id": cambio.change_id, "titulo": cambio.titulo,
                   "gatillo": cambio.gatillo, "declarado_por": cambio.declarado_por},
        "resumen": resumen,
        "impactados": impactados,
        "notificaciones_interfaz": ev.notificaciones_interfaz,
    }


def _plantilla_proximos_pasos(ev, cambio) -> list:
    """Pasos deterministas a partir de la evaluacion del motor (sin LLM)."""
    resumen = ev.resumen()
    dentro = [r for r in ev.resultados if r.estado == "DENTRO"]
    revisar = [r for r in ev.resultados if r.estado == "REVISAR"]
    fuera = [r for r in ev.resultados if r.estado == "FUERA"]
    pasos = [
        f"Ratificar el cambio **{cambio.change_id}** ({cambio.titulo}) con el "
        f"ingeniero responsable antes de propagarlo a la base documental.",
        f"Coordinar la revision de **{len(dentro)}** documento(s) DENTRO y "
        f"**{len(revisar)}** REVISAR con las especialidades correspondientes.",
    ]
    if ev.notificaciones_interfaz:
        pasos.append(
            f"Notificar **{len(ev.notificaciones_interfaz)}** interfaz(es) hacia "
            "C-02: el impacto cruza el alcance declarado (semilla, no filtro)."
        )
    pasos.append(
        f"Archivar la justificacion de los **{len(fuera)}** documentos descartados "
        "(cada FUERA tiene una razon registrada; auditoria del cierre)."
    )
    return pasos


def proponer_proximos_pasos(ev, cambio, cliente_llm=None) -> dict:
    """Propone pasos de gestion tras un analisis de impacto.

    El LLM SOLO redacta acciones a partir de la evaluacion del motor (resumen,
    documentos impactados, interfaces); nunca decide resultados. Sin LLM:
    plantilla determinista.

    Devuelve {"pasos": [...], "origen": "llm" | "plantilla"}.
    """
    if cliente_llm is None and hay_llm():
        try:
            import anthropic

            cliente_llm = anthropic.Anthropic()
        except Exception:
            cliente_llm = None

    if cliente_llm is not None:
        try:
            pasos = _llm_proximos_pasos(ev, cambio, cliente_llm)
            if pasos:
                return {"pasos": pasos, "origen": "llm"}
        except Exception:
            pass

    return {"pasos": _plantilla_proximos_pasos(ev, cambio), "origen": "plantilla"}


def _llm_proximos_pasos(ev, cambio, cliente_llm) -> Optional[list]:
    """Pide al LLM la lista JSON de pasos de gestion (validada como strings)."""
    contexto = (
        "Eres el jefe de gestion de proyectos de una ingenieria. Te entrego el "
        "resultado del analisis de impacto de un cambio de diseno (motor de reglas "
        "+ grafo, determinista). Propon una lista de EXACTAMENTE 3 a 5 pasos de "
        "gestion concretos y ejecutables, en espanol, uno por linea. Usa SOLO los "
        "datos que se te entregan; no inventes documentos ni especialidades. "
        "Formato: una accion por linea, sin numerar.\n\n"
        "RESULTADO DEL MOTOR (no editable):\n" + json.dumps(_contexto_evaluacion(ev, cambio), ensure_ascii=False)
    )
    resp = cliente_llm.messages.create(
        model=modelo_llm(),
        max_tokens=400,
        system="Devuelves SOLO la lista de pasos, una accion por linea.",
        messages=[{"role": "user", "content": contexto}],
    )
    contenido = "".join(b.text for b in resp.content if b.type == "text")
    pasos = [linea.strip().lstrip("-*0123456789.) ") for linea in contenido.splitlines() if linea.strip()]
    pasos = [p for p in pasos if len(p) > 10]
    return pasos[:5] if 3 <= len(pasos) <= 5 else pasos[:5] or None


if __name__ == "__main__":
    r = traducir_cambio("sube el coeficiente sismico en el area 3400")
    print("origen:", r["origen"])
    print("parametros:", r["cambio"].parametros_delta(), "| normas:", r["cambio"].normas_delta())
    q = consultar("que documentos se refieren a la estructura de la nave de flotacion?")
    print("consulta origen:", q["origen"])
    print("citas:", q["citas"])
    print(q["respuesta"][:300])