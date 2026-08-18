# -*- coding: utf-8 -*-
"""Métricas de comparación: recall, precisión y confusiones contra ground truth.

El comparador responde la pregunta del mensaje M1: cuántos documentos
impactados detecta cada método y cuántos omite o confunde.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Set

import pandas as pd

from src.motor import Evaluacion


@dataclass
class ResultadoMetodo:
    metodo: str
    encontrados: List[str] = field(default_factory=list)
    tp: List[str] = field(default_factory=list)
    fp: List[str] = field(default_factory=list)
    perdidos: List[str] = field(default_factory=list)
    recall: float = 0.0
    precision: float = 0.0

    def a_dict(self) -> dict:
        return {
            "metodo": self.metodo,
            "encontrados": len(self.encontrados),
            "tp": len(self.tp),
            "fp": len(self.fp),
            "perdidos": len(self.perdidos),
            "recall": round(self.recall, 3),
            "precision": round(self.precision, 3),
            "docs_tp": self.tp,
            "docs_fp": self.fp,
            "docs_perdidos": self.perdidos,
        }


def _relevantes(change_id: str) -> Set[str]:
    gt = pd.read_csv("corpus/ground_truth.csv")
    gt = gt[(gt["change_id"] == change_id) & (gt["estado_esperado"].isin(["DENTRO", "REVISAR"]))]
    return set(gt["doc_number"])


def _evaluar_metodo(change_id: str, metodo: str, encontrados: List[str]) -> ResultadoMetodo:
    relevantes = _relevantes(change_id)
    conjunto = set(encontrados)
    tp = sorted(conjunto & relevantes)
    fp = sorted(conjunto - relevantes)
    perdidos = sorted(relevantes - conjunto)
    recall = len(tp) / len(relevantes) if relevantes else 0.0
    precision = len(tp) / len(conjunto) if conjunto else 0.0
    return ResultadoMetodo(
        metodo=metodo, encontrados=sorted(conjunto), tp=tp, fp=fp,
        perdidos=perdidos, recall=recall, precision=precision,
    )


def comparar(
    change_id: str,
    keyword: List[str],
    semantica: List[str],
    motor: Evaluacion,
) -> List[ResultadoMetodo]:
    """Compara los tres métodos para un cambio."""
    motor_dentro = [r.doc_number for r in motor.resultados if r.estado == "DENTRO"]
    return [
        _evaluar_metodo(change_id, "keyword", keyword),
        _evaluar_metodo(change_id, "semantica", semantica),
        _evaluar_metodo(change_id, "motor", motor_dentro),
    ]


def tabla_comparativa(change_id: str, keyword, semantica, motor: Evaluacion) -> pd.DataFrame:
    resultados = comparar(change_id, keyword, semantica, motor)
    return pd.DataFrame([r.a_dict() for r in resultados])


def confusos_por_documento(
    change_id: str, keyword: List[str], semantica: List[str], motor: Evaluacion
) -> pd.DataFrame:
    """Matriz de cobertura: qué método ve cada documento relevante."""
    gt = pd.read_csv("corpus/ground_truth.csv")
    gt = gt[(gt["change_id"] == change_id) & (gt["estado_esperado"].isin(["DENTRO", "REVISAR"]))]
    k = set(keyword)
    s = set(semantica)
    m = {r.doc_number for r in motor.resultados if r.estado == "DENTRO"}
    filas = []
    for _, row in gt.sort_values("doc_number").iterrows():
        filas.append({
            "doc_number": row["doc_number"],
            "estado_esperado": row["estado_esperado"],
            "keyword": "✓" if row["doc_number"] in k else "—",
            "semantica": "✓" if row["doc_number"] in s else "—",
            "motor": "✓" if row["doc_number"] in m else "—",
            "razon": row.get("razon", ""),
        })
    return pd.DataFrame(filas)


if __name__ == "__main__":
    from src.baseline import buscar_palabra_clave
    from src.extraccion import extraer_fichas_corpus
    from src.grafo import GrafoGobernanza
    from src.motor import evaluar
    from src.semantica import buscar_semantica_impl

    fichas = extraer_fichas_corpus()
    grafo = GrafoGobernanza()
    grafo.construir(fichas)

    for cid in ["CHG-DEMO-01", "CHG-DEMO-02"]:
        k = list(buscar_palabra_clave(cid)["doc_number"])
        s = list(buscar_semantica_impl(cid, top_k=8)["doc_number"])
        ev = evaluar(cid, fichas, grafo)
        tabla = tabla_comparativa(cid, k, s, ev)
        print("=" * 60)
        print(cid)
        print(tabla[["metodo", "encontrados", "tp", "fp", "perdidos", "recall", "precision"]].to_string(index=False))
