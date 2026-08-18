# -*- coding: utf-8 -*-
"""Extracción determinista de fichas técnicas desde documentos markdown.

Sin LLM en el camino crítico: cada documento se parsea por secciones, se
cruzan los sinónimos del diccionario de parámetros y se registran normas,
referencias y tags de equipo con su sección de origen.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional

import yaml

from src.modelos import Ficha, Parametro

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RE_DOC = re.compile(r"PRJ-\d{4}-[A-Z]{3}-[A-Z]{3}-\d{4}")
RE_NORMA = re.compile(
    r"(NCh\s?\d+(?::\d{4})?|ISO\s?\d+[-\d]*|ASME\s?B31\.\d|AISC\s?\d+[-\d]*"
    r"|ASTM\s?D\d+|AWS\s?D1\.\d|ACI\s?\d+[-\d]*)"
)
RE_TAG = re.compile(r"\b[A-Z]{1,3}-\d{3,4}\b")
RE_SECCION = re.compile(r"^##\s+(\d)\.\s+(.*)$")


def cargar_diccionario(path: Optional[str] = None) -> Dict[str, Parametro]:
    path = path or os.path.join(ROOT, "config", "diccionario_parametros.yaml")
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {p["codigo"]: Parametro(
        codigo=p["codigo"], nombre=p["nombre"], dominio=p["dominio"],
        unidad=p.get("unidad", ""), sinonimos=p.get("sinonimos", [])) for p in data}


def _normalizar(texto: str) -> str:
    import unicodedata
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    return texto.lower()


def _parse_secciones(texto: str) -> Dict[str, str]:
    """Separa el documento en secciones por encabezado '## N. Título'."""
    secciones: Dict[str, str] = {}
    actual = "0"
    buffer = []
    for linea in texto.splitlines():
        m = RE_SECCION.match(linea.strip())
        if m:
            if buffer:
                secciones[actual] = "\n".join(buffer)
            actual = m.group(1)
            buffer = []
        else:
            buffer.append(linea)
    if buffer:
        secciones[actual] = "\n".join(buffer)
    return secciones


def _es_contexto_declaracion(linea: str, tabla: bool = False) -> bool:
    """True si la línea/contexto parece una declaración de valor (DEFINE)."""
    if "=" in linea or ":" in linea:
        return True
    if tabla:
        celdas = [c.strip() for c in linea.split("|") if c.strip()]
        if len(celdas) >= 2:
            # celdas[0] es el nombre del parámetro; celdas[1..] deben tener número
            resto = " ".join(celdas[1:])
            if re.search(r"\d", resto) and not re.search(r"\d", celdas[0]):
                return True
    return False


def extraer_ficha(
    texto: str,
    doc_number: str,
    diccionario: Dict[str, Parametro],
    documentos_existentes: Optional[set] = None,
) -> Ficha:
    secciones = _parse_secciones(texto)
    cuerpo = "\n".join(secciones.values())

    # Normas referenciadas (sección 3 principalmente, pero se recorre todo)
    normas_vistas = {}
    for m in RE_NORMA.finditer(cuerpo):
        cod = m.group(1).replace(" ", "").strip().rstrip(".,;")
        seccion = "3"
        for s, contenido in secciones.items():
            if m.group(0) in contenido:
                seccion = s
                break
        if cod not in normas_vistas:
            ver = ""
            vm = re.search(re.escape(cod) + r"[:.](\d{4})", cuerpo)
            if vm:
                ver = vm.group(1)
            normas_vistas[cod] = {"codigo": cod, "version": ver, "seccion": seccion}
    normas_ref = list(normas_vistas.values())

    # Documentos referenciados (patrón PRJ-...)
    docs_vistos = []
    for m in RE_DOC.finditer(cuerpo):
        cod = m.group(0)
        if cod != doc_number and cod not in docs_vistos:
            docs_vistos.append(cod)
    if documentos_existentes is not None:
        docs_vistos = [d for d in docs_vistos if d in documentos_existentes]

    # Parámetros: cruce de sinónimos, registro de termino_literal y sección
    parametros_definidos = []
    parametros_usados = []
    normalizado = _normalizar(cuerpo)

    for cod, param in diccionario.items():
        for sin in sorted(param.sinonimos, key=len, reverse=True):
            sin_n = _normalizar(sin)
            if not sin_n:
                continue
            es_simple = len(sin_n) == 1
            idx = 0
            encontrado = False
            while True:
                pos = normalizado.find(sin_n, idx)
                if pos == -1:
                    break
                idx = pos + len(sin_n)
                # Sinónimos de un solo carácter: solo valen como token
                # aislado dentro de una fila de tabla de la sección 4
                if es_simple and not _es_token_aislado(normalizado, pos, sin_n):
                    continue
                # Sección de origen
                seccion = "0"
                for s, contenido in secciones.items():
                    if sin_n in _normalizar(contenido):
                        seccion = s
                        break
                # Buscar la línea de contexto para decidir define/usa
                linea_contexto = _linea_en(normalizado, pos, len(sin_n))
                define = False
                if seccion == "4":
                    es_tabla = linea_contexto.startswith("|")
                    if _es_contexto_declaracion(linea_contexto, tabla=es_tabla):
                        define = True
                registro = {
                    "codigo": cod,
                    "termino_literal": sin,
                    "seccion": seccion,
                    "contexto": linea_contexto.strip()[:200],
                }
                (parametros_definidos if define else parametros_usados).append(registro)
                encontrado = True
                break  # primera forma (la más específica) por parámetro
            if encontrado:
                break  # no seguir probando sinónimos de este parámetro

    # Tags de equipo
    tags = []
    for m in RE_TAG.finditer(cuerpo):
        if m.group(0) not in tags:
            tags.append(m.group(0))

    ficha = Ficha(
        doc_number=doc_number,
        normas_referenciadas=normas_ref,
        parametros_definidos=parametros_definidos,
        parametros_usados=parametros_usados,
        docs_referenciados=docs_vistos,
        tags_equipo=tags,
        confianza_extraccion=1.0,
    )
    return ficha


def _es_token_aislado(texto: str, pos: int, token: str) -> bool:
    """Verifica que el token de un carácter esté aislado (no dentro de una palabra,
    ni pegado a guiones o apóstrofes: p.ej. C-01, EST-CRD, f'c)."""
    antes = texto[pos - 1] if pos > 0 else " "
    despues = texto[pos + len(token)] if pos + len(token) < len(texto) else " "
    return (not antes.isalnum() and antes not in "-'"
            and not despues.isalnum() and despues not in "-'")


def _linea_en(texto_normalizado: str, pos: int, largo: int) -> str:
    inicio = texto_normalizado.rfind("\n", 0, pos) + 1
    fin = texto_normalizado.find("\n", pos + largo)
    if fin == -1:
        fin = len(texto_normalizado)
    return texto_normalizado[inicio:fin]


def extraer_fichas_corpus(diccionario: Optional[Dict[str, Parametro]] = None) -> Dict[str, Ficha]:
    import pandas as pd

    registro_path = os.path.join(ROOT, "corpus", "registro.csv")
    docs_dir = os.path.join(ROOT, "corpus", "docs")
    df = pd.read_csv(registro_path)
    existentes = set(df["doc_number"].tolist())
    diccionario = diccionario or cargar_diccionario()

    fichas = {}
    for _, row in df.iterrows():
        archivo = os.path.join(docs_dir, row["archivo"])
        with open(archivo, encoding="utf-8") as f:
            texto = f.read()
        fichas[row["doc_number"]] = extraer_ficha(
            texto, row["doc_number"], diccionario, existentes
        )
    return fichas


if __name__ == "__main__":
    fichas = extraer_fichas_corpus()
    print("Fichas extraídas:", len(fichas))
    for num, f in fichas.items():
        print(num, "| normas:", len(f.normas_referenciadas),
              "| define:", [p["codigo"] for p in f.parametros_definidos],
              "| usa:", [p["codigo"] for p in f.parametros_usados],
              "| refs:", f.docs_referenciados)
