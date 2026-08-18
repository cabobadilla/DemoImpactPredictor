# -*- coding: utf-8 -*-
"""Precomputa los artefactos de la demo y los commitea.

- data/fichas.json  : fichas técnicas extraídas de forma determinista.
- data/grafo.json   : grafo de gobernanza (NetworkX serializado).
- data/embeddings.db: embeddings semánticos (API si hay clave, TF-IDF si no).

Con esto la app arranca en modo caché sin conexión a la API.
Uso: PYTHONPATH=. .venv/bin/python scripts/precomputar.py [--extraer]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.extraccion import extraer_fichas_corpus  # noqa: E402
from src.grafo import GrafoGobernanza  # noqa: E402
from src.semantica import buscar_semantica_impl, _leer_cache_info  # noqa: E402

DATA_DIR = os.path.join(ROOT, "data")


def precomputar_fichas() -> str:
    fichas = extraer_fichas_corpus()
    ruta = os.path.join(DATA_DIR, "fichas.json")
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({num: ficha.to_dict() for num, ficha in fichas.items()}, f, ensure_ascii=False, indent=2)
    print(f"fichas.json: {len(fichas)} fichas")
    return ruta


def precomputar_grafo() -> str:
    fichas = extraer_fichas_corpus()
    grafo = GrafoGobernanza()
    grafo.construir(fichas)
    ruta = grafo.guardar()
    print(f"grafo.json: {grafo.grafo.number_of_nodes()} nodos, {grafo.grafo.number_of_edges()} aristas")
    return ruta


def precomputar_embeddings(usar_api: bool) -> str:
    cambios_dir = os.path.join(ROOT, "corpus", "cambios")
    change_ids = sorted(
        os.path.splitext(n)[0] for n in os.listdir(cambios_dir) if n.endswith(".yaml")
    )
    for change_id in change_ids:
        buscar_semantica_impl(change_id, top_k=8, usar_api=usar_api)
    info = _leer_cache_info()
    print(f"embeddings.db: {info['n']} vectores, modelo {info['modelo']}")
    return os.path.join(DATA_DIR, "embeddings.db")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--extraer", action="store_true", help="Re-extraer fichas desde los docs")
    parser.add_argument("--sin-api", action="store_true", help="Forzar fallback TF-IDF")
    args = parser.parse_args()

    precomputar_fichas()
    precomputar_grafo()
    precomputar_embeddings(usar_api=not args.sin_api)
    print("Precomputación completa.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
