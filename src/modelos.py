# -*- coding: utf-8 -*-
"""Dataclasses de dominio para la demo de impacto."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Documento:
    numero: str
    titulo: str
    area: str
    especialidad: str
    tipo: str
    revision: str
    contrato: str
    archivo: str = ""


@dataclass
class Parametro:
    codigo: str
    nombre: str
    dominio: str
    unidad: str
    sinonimos: List[str] = field(default_factory=list)


@dataclass
class Norma:
    codigo: str
    version: str = ""


@dataclass
class Ficha:
    doc_number: str
    normas_referenciadas: List[Dict[str, str]] = field(default_factory=list)
    parametros_definidos: List[Dict[str, Any]] = field(default_factory=list)
    parametros_usados: List[Dict[str, Any]] = field(default_factory=list)
    docs_referenciados: List[str] = field(default_factory=list)
    tags_equipo: List[str] = field(default_factory=list)
    confianza_extraccion: float = 1.0

    def to_dict(self) -> dict:
        return {
            "doc_number": self.doc_number,
            "normas_referenciadas": self.normas_referenciadas,
            "parametros_definidos": self.parametros_definidos,
            "parametros_usados": self.parametros_usados,
            "docs_referenciados": self.docs_referenciados,
            "tags_equipo": self.tags_equipo,
            "confianza_extraccion": self.confianza_extraccion,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Ficha":
        return cls(
            doc_number=d["doc_number"],
            normas_referenciadas=d.get("normas_referenciadas", []),
            parametros_definidos=d.get("parametros_definidos", []),
            parametros_usados=d.get("parametros_usados", []),
            docs_referenciados=d.get("docs_referenciados", []),
            tags_equipo=d.get("tags_equipo", []),
            confianza_extraccion=d.get("confianza_extraccion", 1.0),
        )


@dataclass
class Cambio:
    change_id: str
    titulo: str
    gatillo: str
    fecha_deteccion: str
    declarado_por: str
    delta: Dict[str, Any] = field(default_factory=dict)
    alcance_declarado: Dict[str, Any] = field(default_factory=dict)
    magnitud_cualitativa: str = ""

    def parametros_delta(self) -> List[str]:
        return [p.get("codigo") for p in self.delta.get("parametros", [])]

    def normas_delta(self) -> List[str]:
        return [n.get("codigo") for n in self.delta.get("normas", [])]

    def dominios_delta(self) -> List[str]:
        return self.delta.get("dominios", [])

    def areas_alcance(self) -> List[str]:
        return self.alcance_declarado.get("areas", [])

    def contratos_alcance(self) -> List[str]:
        return self.alcance_declarado.get("contratos", [])


@dataclass
class ResultadoDoc:
    doc_number: str
    estado: str  # DENTRO | REVISAR | FUERA
    regla: str
    grado: int
    confianza: float
    ruta: List[str] = field(default_factory=list)
    evidencia: str = ""
    seccion_evidencia: str = ""
    sin_huella_textual: bool = False
    notificacion_interfaz: bool = False
    contrato: str = ""


@dataclass
class Evaluacion:
    change_id: str
    resultados: List[ResultadoDoc] = field(default_factory=list)
    notificaciones_interfaz: List[dict] = field(default_factory=list)
    reglas_aplicadas: List[dict] = field(default_factory=list)

    def resumen(self) -> dict:
        dentro = [r for r in self.resultados if r.estado == "DENTRO"]
        revisar = [r for r in self.resultados if r.estado == "REVISAR"]
        fuera = [r for r in self.resultados if r.estado == "FUERA"]
        return {
            "DENTRO": len(dentro),
            "REVISAR": len(revisar),
            "FUERA": len(fuera),
            "total": len(self.resultados),
        }
