# -*- coding: utf-8 -*-
"""Grafo de gobernanza documental.

Nodos: documentos, parámetros y normas. Aristas:
- DEFINE: el documento fija el valor de un parámetro (raíz de propagación).
- USA: el documento usa un parámetro.
- REFERENCIA: el documento referencia a otro documento (la propagación fluye
  del referenciado hacia el que referencia, es decir, de la raíz a las hojas).
- CONTIENE: el documento cita una norma.

Los datos se serializan a data/grafo.json para arranque offline.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

from src.extraccion import extraer_fichas_corpus
from src.modelos import Ficha

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")

# Máximo de saltos de propagación permitidos por REFERENCIA
MAX_SALTOS = 4


class GrafoGobernanza:
    def __init__(self) -> None:
        self.grafo: nx.DiGraph = nx.DiGraph()

    # ── Construcción ──────────────────────────────────────────────────────
    def construir(self, fichas: Dict[str, Ficha]) -> None:
        self.grafo.clear()
        for num, ficha in fichas.items():
            self.grafo.add_node(
                f"doc:{num}",
                tipo="documento",
                doc_number=num,
            )
        for num, ficha in fichas.items():
            origen = f"doc:{num}"
            for ref in ficha.docs_referenciados:
                destino = f"doc:{ref}"
                if self.grafo.has_node(destino):
                    self.grafo.add_edge(destino, origen, tipo="REFERENCIA", peso=1.0)
            for p in ficha.parametros_definidos:
                nodo_p = self._nodo_parametro(p["codigo"])
                self.grafo.add_edge(origen, nodo_p, tipo="DEFINE", peso=1.0)
            for p in ficha.parametros_usados:
                nodo_p = self._nodo_parametro(p["codigo"])
                self.grafo.add_edge(nodo_p, origen, tipo="USA", peso=0.8)
            for n in ficha.normas_referenciadas:
                nodo_n = self._nodo_norma(n["codigo"])
                self.grafo.add_edge(origen, nodo_n, tipo="CONTIENE", peso=1.0)

    def _nodo_parametro(self, codigo: str) -> str:
        nodo = f"param:{codigo}"
        if not self.grafo.has_node(nodo):
            self.grafo.add_node(nodo, tipo="parametro", codigo=codigo)
        return nodo

    def _nodo_norma(self, codigo: str) -> str:
        nodo = f"norma:{codigo}"
        if not self.grafo.has_node(nodo):
            self.grafo.add_node(nodo, tipo="norma", codigo=codigo)
        return nodo

    # ── Consulta ──────────────────────────────────────────────────────────
    def referencias_de(self, doc_number: str) -> List[str]:
        """Docs a los que este documento referencia (vecinos 'entrantes' del doc)."""
        return [
            n.split(":", 1)[1]
            for n in self.grafo.successors(f"doc:{doc_number}")
            if n.startswith("doc:")
        ]

    def documentos_que_referencian(self, doc_number: str) -> List[str]:
        """Docs que referencian a este (propagación: referenciado -> que referencia)."""
        return [
            n.split(":", 1)[1]
            for n in self.grafo.successors(f"doc:{doc_number}")
            if n.startswith("doc:")
        ]

    def propagar(self, raices: List[str], max_saltos: int = MAX_SALTOS) -> Dict[str, int]:
        """BFS sobre REFERENCIA desde las raíces. Devuelve {doc_number: grado}."""
        resultados: Dict[str, int] = {}
        por_visitar: List[Tuple[str, int]] = [(f"doc:{r}", 0) for r in raices]
        visitados = set()
        while por_visitar:
            nodo, grado = por_visitar.pop(0)
            if nodo in visitados or grado > max_saltos:
                continue
            visitados.add(nodo)
            if nodo.startswith("doc:"):
                num = nodo.split(":", 1)[1]
                if num not in resultados or grado < resultados[num]:
                    resultados[num] = grado
            for vecino in self.grafo.successors(nodo):
                por_visitar.append((vecino, grado + 1))
        return resultados

    # ── Persistencia ──────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        nodos = []
        for n, datos in self.grafo.nodes(data=True):
            nodos.append({"nodo": n, **datos})
        aristas = [
            {"origen": u, "destino": v, "tipo": d.get("tipo"), "peso": d.get("peso")}
            for u, v, d in self.grafo.edges(data=True)
        ]
        return {"nodos": nodos, "aristas": aristas}

    @classmethod
    def from_dict(cls, data: dict) -> "GrafoGobernanza":
        g = cls()
        for n in data.get("nodos", []):
            nodo = n.pop("nodo")
            g.grafo.add_node(nodo, **n)
        for a in data.get("aristas", []):
            g.grafo.add_edge(a["origen"], a["destino"], tipo=a.get("tipo"), peso=a.get("peso"))
        return g

    def guardar(self, ruta: Optional[str] = None) -> str:
        ruta = ruta or os.path.join(DATA_DIR, "grafo.json")
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        return ruta

    @classmethod
    def cargar(cls, ruta: Optional[str] = None) -> "GrafoGobernanza":
        ruta = ruta or os.path.join(DATA_DIR, "grafo.json")
        with open(ruta, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


def construir_y_guardar() -> GrafoGobernanza:
    fichas = extraer_fichas_corpus()
    grafo = GrafoGobernanza()
    grafo.construir(fichas)
    grafo.guardar()
    return grafo


if __name__ == "__main__":
    g = construir_y_guardar()
    print(f"Grafo: {g.grafo.number_of_nodes()} nodos, {g.grafo.number_of_edges()} aristas")
    for num in ["PRJ-3400-EST-MCA-0042", "PRJ-3400-CIV-MCA-0055"]:
        print(num, "referenciados:", g.referencias_de(num))
