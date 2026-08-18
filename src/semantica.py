# -*- coding: utf-8 -*-
"""Búsqueda semántica sobre embeddings.

Usa embeddings reales vía API (OpenAI) si hay clave y red; si no, cae a
TF-IDF determinista (offline). Los embeddings precomputados se persisten en
data/embeddings.db para arranque en modo caché sin conexión.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from typing import List, Optional

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "data", "embeddings.db")


def _hash(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()[:16]


def _init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS embeddings (
            clave TEXT PRIMARY KEY,
            modelo TEXT,
            vector TEXT
        )"""
    )


def _leer_embeddings_cache() -> dict:
    if not os.path.exists(DB_PATH):
        return {}
    conn = sqlite3.connect(DB_PATH)
    try:
        _init_db(conn)
        filas = conn.execute("SELECT clave, vector FROM embeddings").fetchall()
        return {clave: np.frombuffer(bytes.fromhex(vec), dtype=np.float32) for clave, vec in filas}
    finally:
        conn.close()


def _guardar_embeddings_cache(datos: dict, modelo: str) -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        _init_db(conn)
        for clave, vec in datos.items():
            conn.execute(
                "INSERT OR REPLACE INTO embeddings (clave, modelo, vector) VALUES (?, ?, ?)",
                (clave, modelo, vec.astype(np.float32).tobytes().hex()),
            )
        conn.commit()
    finally:
        conn.close()


def _openai_embedding(textos: List[str], modelo: str = "text-embedding-3-small") -> Optional[np.ndarray]:
    """Devuelve matriz (n, d) o None si no hay clave/red."""
    try:
        import openai
    except ImportError:
        return None
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    client = openai.OpenAI(api_key=api_key)
    try:
        resp = client.embeddings.create(model=modelo, input=textos)
        return np.array([d.embedding for d in resp.data], dtype=np.float32)
    except Exception:
        return None


def _tfidf_embeddings(textos: List[str]) -> np.ndarray:
    from sklearn.feature_extraction.text import TfidfVectorizer

    vec = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
    return vec.fit_transform(textos).toarray().astype(np.float32)


def _normalizar(v: np.ndarray) -> np.ndarray:
    normas = np.linalg.norm(v, axis=1, keepdims=True)
    normas[normas == 0] = 1.0
    return v / normas


def _embed(textos: List[str], usar_api: bool = True) -> tuple[np.ndarray, str]:
    # Fallback TF-IDF: determinista, sobre todo el corpus, sin cache
    if not usar_api or not os.environ.get("OPENAI_API_KEY"):
        return _normalizar(_tfidf_embeddings(textos)), "tfidf"

    cache = _leer_embeddings_cache()
    claves = [_hash(t) for t in textos]
    faltantes = [(t, c) for t, c in zip(textos, claves) if c not in cache]

    modelo = "text-embedding-3-small"
    if faltantes:
        vecs = _openai_embedding([t for t, _ in faltantes], modelo)
        if vecs is None:
            return _normalizar(_tfidf_embeddings(textos)), "tfidf"
        nuevos = {c: vec for (_, c), vec in zip(faltantes, vecs)}
        for (_, c), vec in zip(faltantes, vecs):
            cache[c] = vec
        _guardar_embeddings_cache(nuevos, modelo)

    matriz = np.stack([cache[c] for c in claves])
    return _normalizar(matriz), modelo


def buscar_semantica_texto(query: str, top_k: int = 8, usar_api: bool = True) -> dict:
    """Busca los documentos más similares a una consulta textual libre.

    Devuelve dict con 'doc_number', 'similitud' y 'modelo'.
    """
    import pandas as pd

    from src.baseline import _leer_docs, _leer_textos

    df = _leer_docs()
    textos = _leer_textos()
    docs = [textos.get(a, "") for a in df["archivo"]]
    matriz, modelo = _embed(docs + [query], usar_api=usar_api)
    sims = matriz[-1] @ matriz[:-1].T
    top = sims.argsort()[::-1][:top_k]
    return {
        "doc_number": [df.iloc[i]["doc_number"] for i in top],
        "similitud": [round(float(sims[i]), 3) for i in top],
        "modelo": modelo,
    }


def buscar_semantica_impl(change_id: str, top_k: int = 8, usar_api: bool = True) -> dict:
    """Busca los documentos más similares a la descripción del cambio.

    Devuelve dict con 'doc_number', 'similitud' y 'modelo'.
    """
    import yaml

    from src.baseline import _cargar_cambio

    cambio = _cargar_cambio(change_id)
    query = cambio.get("titulo", "") + ". " + " ".join(
        p.get("nombre_local", "") for p in cambio.get("delta", {}).get("parametros", [])
    )
    return buscar_semantica_texto(query, top_k=top_k, usar_api=usar_api)


def _leer_cache_info() -> dict:
    if not os.path.exists(DB_PATH):
        return {"modelo": "tfidf", "n": 0}
    conn = sqlite3.connect(DB_PATH)
    try:
        _init_db(conn)
        fila = conn.execute("SELECT modelo, COUNT(*) FROM embeddings GROUP BY modelo ORDER BY COUNT(*) DESC").fetchone()
        return {"modelo": fila[0] if fila else "tfidf", "n": fila[1] if fila else 0}
    finally:
        conn.close()


if __name__ == "__main__":
    r = buscar_semantica_impl("CHG-DEMO-01")
    print("modelo:", r["modelo"])
    for n, s in zip(r["doc_number"], r["similitud"]):
        print(f"  {n}: {s}")
