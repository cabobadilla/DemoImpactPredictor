# -*- coding: utf-8 -*-
"""Métodos de comparación: búsqueda por palabra clave y búsqueda semántica.

Sin LLM en el camino crítico. La semántica usa embeddings reales vía API con
fallback TF-IDF si no hay clave o red. Devuelve los documentos encontrados para
un cambio, listos para compararse contra el ground truth.
"""
from __future__ import annotations

import os
import re
import unicodedata
from typing import Dict, List, Optional

import pandas as pd
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RE_DOC = re.compile(r"PRJ-\d{4}-[A-Z]{3}-[A-Z]{3}-\d{4}")


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()


def _cargar_cambio(change_id: str) -> dict:
    ruta = os.path.join(ROOT, "corpus", "cambios", f"{change_id}.yaml")
    with open(ruta, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _cargar_diccionario() -> Dict[str, list]:
    with open(os.path.join(ROOT, "config", "diccionario_parametros.yaml"), encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {p["codigo"]: p["sinonimos"] for p in data}


def _leer_docs() -> pd.DataFrame:
    return pd.read_csv(os.path.join(ROOT, "corpus", "registro.csv"))


def _leer_textos() -> Dict[str, str]:
    docs_dir = os.path.join(ROOT, "corpus", "docs")
    textos = {}
    for archivo in os.listdir(docs_dir):
        if archivo.endswith(".md"):
            with open(os.path.join(docs_dir, archivo), encoding="utf-8") as f:
                textos[archivo] = f.read()
    return textos


def _terminos_delta(delta: dict) -> List[str]:
    """Términos de un delta de cambio (parámetros + normas), normalizados."""
    dicc = _cargar_diccionario()
    terminos = set()
    for p in delta.get("parametros", []):
        for sin in dicc.get(p.get("codigo", ""), [p.get("nombre_local", "")]):
            terminos.add(_normalizar(sin))
        if p.get("nombre_local"):
            terminos.add(_normalizar(p["nombre_local"]))
    for n in delta.get("normas", []):
        terminos.add(_normalizar(n.get("codigo", "")))
        terminos.add(_normalizar(n.get("version_nueva", "")))
    return [t for t in terminos if t]


def _terminos_del_cambio(change_id: str) -> List[str]:
    """Términos del delta + sus sinónimos, normalizados (búsqueda textual)."""
    cambio = _cargar_cambio(change_id)
    return _terminos_delta(cambio.get("delta", {}))


def _docs_con_terminos(terminos: List[str]) -> pd.DataFrame:
    """Documentos cuyo texto contiene algún término normalizado."""
    df = _leer_docs()
    textos = _leer_textos()
    filas = []
    for _, row in df.iterrows():
        texto = _normalizar(textos.get(row["archivo"], ""))
        coincide = False
        for t in terminos:
            if len(t) == 1:
                # Token de 1 carácter: solo como celda aislada, nunca pegado a
                # guiones o letras ("C-01", "f'c", "EST-CRD")
                if re.search(r"(?<![\w'|-])" + re.escape(t) + r"(?![\w'|-])", texto):
                    coincide = True
                    break
            elif t in texto:
                coincide = True
                break
        if coincide:
            filas.append(row["doc_number"])
    return pd.DataFrame({"doc_number": filas})


def buscar_palabra_clave(change_id: str) -> pd.DataFrame:
    """Coincidencia textual de los términos del delta sobre el documento completo."""
    return _docs_con_terminos(_terminos_del_cambio(change_id))


def buscar_palabra_clave_delta(delta: dict) -> pd.DataFrame:
    """Palabra clave a partir de un delta de cambio arbitrario (sin YAML).

    Útil para cambios propios creados en la app (p. ej. por el agente NL), cuyo
    delta aún no está persistido como archivo.
    """
    return _docs_con_terminos(_terminos_delta(delta))


def buscar_semantica(change_id: str, top_k: int = 8) -> pd.DataFrame:
    """Similitud sobre embeddings. Sin clave/red: fallback TF-IDF determinista."""
    try:
        from src.semantica import buscar_semantica_impl
        return buscar_semantica_impl(change_id, top_k=top_k)
    except Exception:
        return _fallback_tfidf(change_id, top_k=top_k)


def buscar_semantica_query(query: str, top_k: int = 8) -> dict:
    """Similitud de una consulta libre contra el corpus.

    Devuelve dict con 'doc_number' y 'modelo'. Usa embeddings OpenAI si hay
    clave/red; si no, fallback TF-IDF determinista.
    """
    try:
        from src.semantica import buscar_semantica_texto
        return buscar_semantica_texto(query, top_k=top_k)
    except Exception:
        docs = _fallback_tfidf_query(query, top_k=top_k)
        return {"doc_number": docs, "modelo": "tfidf"}


def _fallback_tfidf_query(query: str, top_k: int = 8) -> list:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    df = _leer_docs()
    textos = _leer_textos()
    corpus = [textos.get(a, "") for a in df["archivo"]]
    vec = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
    tfidf = vec.fit_transform(corpus + [query])
    sim = cosine_similarity(tfidf[-1:], tfidf[:-1]).flatten()
    top = sim.argsort()[::-1][:top_k]
    return [df.iloc[i]["doc_number"] for i in top]


def _fallback_tfidf(change_id: str, top_k: int = 8) -> pd.DataFrame:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    query = " ".join(_terminos_del_cambio(change_id))
    df = _leer_docs()
    textos = _leer_textos()
    corpus = [textos.get(a, "") for a in df["archivo"]]
    vec = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
    tfidf = vec.fit_transform(corpus + [query])
    sim = cosine_similarity(tfidf[-1:], tfidf[:-1]).flatten()
    top = sim.argsort()[::-1][:top_k]
    return pd.DataFrame({"doc_number": [df.iloc[i]["doc_number"] for i in top]})


if __name__ == "__main__":
    r = buscar_palabra_clave("CHG-DEMO-01")
    print("Keyword CHG-DEMO-01:", sorted(r["doc_number"]))
