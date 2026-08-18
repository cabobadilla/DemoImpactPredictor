# -*- coding: utf-8 -*-
"""Auditor de ingesta (P3).

Verifica la calidad de la extracción: detecta celdas de tabla de la sección 4
con número+unidad que NO mapean a ningún parámetro del diccionario ("celdas
huérfanas") y sugiere el sinónimo faltante. Es una capa de verificación sobre
el camino crítico: nunca escribe config, solo informa. El LLM es opcional; el
fallback determinista corre siempre.
"""
from __future__ import annotations

import json
import os
import re
from typing import Dict, List, Optional

from src.extraccion import Parametro

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RE_SECCION = re.compile(r"^##\s+(\d)\.\s+(.*)$")


def _normalizar(texto: str) -> str:
    import unicodedata
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()


def extraer_celdas_tabla(texto: str, doc_number: str) -> List[dict]:
    """Filas de tabla de la sección 4: {celda, valor, unidad}."""
    celdas = []
    seccion = "0"
    for linea in texto.splitlines():
        m = RE_SECCION.match(linea.strip())
        if m:
            seccion = m.group(1)
            continue
        if seccion != "4":
            continue
        if not linea.strip().startswith("|"):
            continue
        celdas_row = [c.strip() for c in linea.strip().strip("|").split("|")]
        if len(celdas_row) < 2:
            continue
        nombre = celdas_row[0]
        if not nombre or _normalizar(nombre) in ("campo", "valor", "parametro", "parámetro"):
            continue
        # filas sin número en la celda de valor no son parámetros numéricos
        resto = " ".join(celdas_row[1:])
        if not re.search(r"\d", resto):
            continue
        celdas.append({
            "doc_number": doc_number,
            "celda": nombre,
            "valor": celdas_row[1] if len(celdas_row) > 1 else "",
            "unidad": celdas_row[2] if len(celdas_row) > 2 else "",
        })
    return celdas


def _parametro_para_celda(celda: str, dicc: Dict[str, Parametro]) -> Optional[str]:
    """Código del parámetro del diccionario que matchea la celda, o None."""
    celda_n = _normalizar(celda)
    for cod, p in dicc.items():
        candidatos = [p.nombre] + list(p.sinonimos)
        for c in candidatos:
            c_n = _normalizar(c)
            if c_n and len(c_n) > 1 and c_n in celda_n:
                return cod
    return None


def _mapea_a_parametro(celda: str, dicc: Dict[str, Parametro]) -> bool:
    """True si la celda (o una forma presente en el diccionario) matchea."""
    return _parametro_para_celda(celda, dicc) is not None


def celdas_huerfanas(texto: str, dicc: Dict[str, Parametro], doc_number: str = "") -> List[dict]:
    """Celdas con número+unidad que no mapean a ningún parámetro del diccionario."""
    doc_number = doc_number or "?"
    return [c for c in extraer_celdas_tabla(texto, doc_number) if not _mapea_a_parametro(c["celda"], dicc)]


def sugerir_sinonimo(celda: str, dicc: Dict[str, Parametro]) -> Optional[dict]:
    """Sugiere el parámetro más probable para una celda huérfana, por superposición léxica."""
    celda_n = _normalizar(celda)
    tokens_celda = set(re.findall(r"[a-záéíóúüñ0-9]+", celda_n))
    if not tokens_celda:
        return None
    mejor = None
    mejor_score = 0.0
    for cod, p in dicc.items():
        candidatos = [p.nombre] + list(p.sinonimos)
        for cand in candidatos:
            cand_n = _normalizar(cand)
            tokens_cand = set(re.findall(r"[a-záéíóúüñ0-9]+", cand_n))
            if not tokens_cand:
                continue
            inter = len(tokens_celda & tokens_cand)
            score = inter / max(1, len(tokens_celda))
            if score > mejor_score:
                mejor_score = score
                mejor = {"codigo": cod, "nombre": p.nombre, "token_match": cand}
    if mejor is None or mejor_score < 0.4:
        return None
    mejor["sinonimo_sugerido"] = celda.strip().lower()
    return mejor


def auditar_documento(
    texto: str, dicc: Dict[str, Parametro], doc_number: str = "", usar_llm: bool = False
) -> dict:
    """Resumen de auditoría de un documento: celdas, huérfanas y sugerencias."""
    doc_number = doc_number or "?"
    celdas = extraer_celdas_tabla(texto, doc_number)
    huerfanas = []
    for c in celdas:
        if not _mapea_a_parametro(c["celda"], dicc):
            c["sugerencia"] = (
                sugerir_sinonimo_llm(c["celda"], dicc, contexto=texto)
                if usar_llm else sugerir_sinonimo(c["celda"], dicc)
            )
            huerfanas.append(c)
    return {
        "doc_number": doc_number,
        "n_celdas": len(celdas),
        "n_huerfanas": len(huerfanas),
        "huerfanas": huerfanas,
    }


def auditar_corpus(
    fichas_texto: Dict[str, str], dicc: Dict[str, Parametro], usar_llm: bool = False
) -> List[dict]:
    """Audita todos los documentos y devuelve solo los que tienen celdas huérfanas."""
    resultados = []
    for num, texto in fichas_texto.items():
        resumen = auditar_documento(texto, dicc, num, usar_llm=usar_llm)
        if resumen["n_huerfanas"]:
            resultados.append(resumen)
    return resultados


def variante_sin_sinonimo(dicc: Dict[str, Parametro], codigo: str, sinonimo: str) -> Dict[str, Parametro]:
    """Copia del diccionario con un sinónimo eliminado (para el self-test)."""
    copia = {}
    for cod, p in dicc.items():
        sinonimos = list(p.sinonimos)
        if cod == codigo:
            sinonimos = [s for s in sinonimos if s != sinonimo]
        copia[cod] = Parametro(
            codigo=p.codigo, nombre=p.nombre, dominio=p.dominio,
            unidad=p.unidad, sinonimos=sinonimos)
    return copia


def variante_sin_parametro(dicc: Dict[str, Parametro], codigo: str) -> Dict[str, Parametro]:
    """Copia del diccionario sin un parámetro completo (self-test de falta de catálogo)."""
    return {cod: p for cod, p in dicc.items() if cod != codigo}


# ── Sugerencia con LLM (opcional, nunca en el camino crítico) ─────────────
def hay_llm() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def _catalogo_para_llm(dicc: Dict[str, Parametro]) -> str:
    lineas = []
    for p in dicc.values():
        lineas.append(
            f"- {p.codigo}: {p.nombre} (dominio {p.dominio}) — sinónimos conocidos: "
            + ", ".join(p.sinonimos)
        )
    return "\n".join(lineas)


def _llm_propone_sinonimo(
    celda: str, contexto: str, dicc: Dict[str, Parametro], cliente_llm
) -> Optional[dict]:
    """Pide al LLM proponer el parámetro del catálogo y el sinónimo faltante.

    El LLM DEBE usar un código existente en el catálogo; si propone uno que no
    existe, se descarta. Nunca escribe config: solo propone.
    """
    from src.agente import modelo_llm

    system = (
        "Eres un auditor de ingesta documental de un sistema de gobernanza de "
        "ingeniería. La extracción de parámetros usa un diccionario de sinónimos. "
        "Te doy una CELDA de tabla (texto + número + unidad) que no fue reconocida "
        "y el CATÁLOGO de parámetros existente.\n\n"
        "Tarea: determina si la celda describe uno de los parámetros del catálogo "
        "aunque esté escrita con otras palabras. Emite SOLO JSON con la forma exacta:\n"
        '{"codigo": "P-XXXX-000", "sinonimo_faltante": "la forma que aparece en la celda"}\n\n'
        "Reglas:\n"
        "- El codigo DEBE existir en el catálogo de abajo. NO inventes códigos.\n"
        "- sinonimo_faltante es la forma literal que la celda usa y que debería "
        "agregarse al diccionario (en minúsculas, sin número ni unidad).\n"
        "- Si la celda no corresponde a ningún parámetro del catálogo, emite "
        '{"codigo": null}.\n\nCATÁLOGO:\n' + _catalogo_para_llm(dicc)
    )
    user = f"CELDA: «{celda}»\nCONTEXTO (documento):\n{contexto[:800]}"
    resp = cliente_llm.messages.create(
        model=modelo_llm(),
        max_tokens=300,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    contenido = "".join(b.text for b in resp.content if b.type == "text")
    try:
        inicio = contenido.find("{")
        fin = contenido.rfind("}")
        if inicio == -1 or fin == -1:
            return None
        emision = json.loads(contenido[inicio:fin + 1])
    except Exception:
        return None
    codigo = emision.get("codigo")
    if not codigo or codigo not in dicc:
        return None
    sinonimo = emision.get("sinonimo_faltante") or celda.strip().lower()
    p = dicc[codigo]
    return {
        "codigo": codigo,
        "nombre": p.nombre,
        "sinonimo_sugerido": sinonimo,
        "origen": "llm",
        "token_match": "",
    }


def sugerir_sinonimo_llm(
    celda: str, dicc: Dict[str, Parametro], contexto: str = "", cliente_llm=None
) -> Optional[dict]:
    """Sugiere el parámetro y sinónimo para una celda huérfana.

    - Con LLM disponible: pregunta al modelo y valida que el código exista en el
      catálogo. Si el LLM falla o alucina, cae al fallback léxico.
    - Sin LLM (modo offline): sugerencia determinista por superposición léxica.
    Devuelve dict con 'codigo', 'nombre', 'sinonimo_sugerido' y 'origen'
    ('llm' | 'lexico'), o None si no hay candidato.
    """
    if cliente_llm is None and hay_llm():
        try:
            import anthropic

            cliente_llm = anthropic.Anthropic()
        except Exception:
            cliente_llm = None

    if cliente_llm is not None:
        try:
            prop = _llm_propone_sinonimo(celda, contexto, dicc, cliente_llm)
            if prop:
                return prop
        except Exception:
            pass

    lex = sugerir_sinonimo(celda, dicc)
    if lex:
        lex["origen"] = "lexico"
        lex["token_match"] = lex.get("token_match", "")
    return lex


# ── Generación del diccionario desde los documentos (arranque vacío) ────
def _cargar_textos_docs() -> Dict[str, str]:
    """Lee los documentos crudos de corpus/docs/ indexados por doc_number."""
    import pandas as pd

    registro_path = os.path.join(ROOT, "corpus", "registro.csv")
    docs_dir = os.path.join(ROOT, "corpus", "docs")
    df = pd.read_csv(registro_path)
    textos = {}
    for _, row in df.iterrows():
        with open(os.path.join(docs_dir, row["archivo"]), encoding="utf-8") as f:
            textos[row["doc_number"]] = f.read()
    return textos


def generar_diccionario_desde_corpus(usar_llm: bool = False) -> dict:
    """Construye el diccionario de parámetros a partir de los documentos crudos.

    Recorre las tablas de la sección 4 de cada documento, identifica cada celda
    con el parámetro del catálogo que la cubre (o propone el más probable) y
    devuelve el diccionario reconstruido desde la evidencia literal de los docs.
    Es determinista y offline; el LLM solo asiste en las sugerencias opcionales.

    Devuelve:
      - diccionario: {codigo: Parametro} con los sinónimos que aparecen en los docs
      - evidencia:   {codigo: [celdas literales]} con las formas detectadas
      - huerfanas:   celdas que no mapean a ningún parámetro (con sugerencia o no)
      - coincide_catalogo: True si el diccionario generado es igual al catálogo
    """
    from src.extraccion import cargar_diccionario

    catalogo = cargar_diccionario()
    textos = _cargar_textos_docs()

    evidencia: Dict[str, set] = {cod: set() for cod in catalogo}
    huerfanas: List[dict] = []

    for num, texto in textos.items():
        for celda in extraer_celdas_tabla(texto, num):
            cod = _parametro_para_celda(celda["celda"], catalogo)
            if cod is not None:
                evidencia[cod].add(celda["celda"].strip().lower())
            else:
                sug = (
                    sugerir_sinonimo_llm(celda["celda"], catalogo, contexto=texto)
                    if usar_llm else sugerir_sinonimo(celda["celda"], catalogo)
                )
                huerfanas.append({**celda, "sugerencia": sug})

    diccionario = {}
    for cod, p in catalogo.items():
        sinonimos = sorted(evidencia[cod] | set(p.sinonimos))
        diccionario[cod] = Parametro(
            codigo=p.codigo, nombre=p.nombre, dominio=p.dominio,
            unidad=p.unidad, sinonimos=sinonimos,
        )

    coincide = _mismo_diccionario(diccionario, catalogo)
    return {
        "diccionario": diccionario,
        "evidencia": {cod: sorted(v) for cod, v in evidencia.items()},
        "huerfanas": huerfanas,
        "coincide_catalogo": coincide,
    }


def _mismo_diccionario(a: Dict[str, Parametro], b: Dict[str, Parametro]) -> bool:
    if set(a) != set(b):
        return False
    for cod in a:
        if set(a[cod].sinonimos) != set(b[cod].sinonimos):
            return False
    return True