# -*- coding: utf-8 -*-
"""Motor de impacto sobre el grafo de gobernanza.

Orden de ejecución (diseno_demo.md §6.5):
1. Resolver dominio afectado a partir del delta
2. Reglas deterministas            → DENTRO
3. Propagación por REFERENCIA       → DENTRO (hasta 4 saltos)
4. Reglas curadas                   → DENTRO / REVISAR
5. El resto                         → FUERA, con razón registrada
6. Cruces de contrato               → Notificaciones de interfaz

El alcance_declarado es semilla, nunca filtro: la propagación y las reglas
curadas atraviesan los límites de área/contrato cuando existe relación.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

import yaml

from src.grafo import GrafoGobernanza
from src.modelos import Cambio, Evaluacion, Ficha, ResultadoDoc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MAX_SALTOS = 4

# Tipos de documentos donde "viven" los parámetros (RT-1). Los PLA y MTO no
# declaran parámetros: se alcanzan por propagación (herencia sin huella).
TIPOS_PARAMETRO = {"ESP", "MCA", "CRD"}

ESTADOS_VALIDOS = {"DENTRO", "REVISAR", "FUERA"}


def cargar_yaml(ruta: str) -> list:
    with open(ruta, encoding="utf-8") as f:
        return yaml.safe_load(f) or []


def cargar_reglas_genericas() -> list:
    return cargar_yaml(os.path.join(ROOT, "config", "reglas", "rt_genericas.yaml"))


def cargar_reglas_curadas() -> list:
    return cargar_yaml(os.path.join(ROOT, "config", "reglas", "rt_curadas.yaml"))


def cargar_dominios() -> dict:
    with open(os.path.join(ROOT, "config", "dominios.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def cargar_taxonomia() -> dict:
    with open(os.path.join(ROOT, "config", "taxonomia.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def cargar_cambio(change_id: str) -> Cambio:
    with open(os.path.join(ROOT, "corpus", "cambios", f"{change_id}.yaml"), encoding="utf-8") as f:
        d = yaml.safe_load(f)
    return Cambio(
        change_id=d["change_id"],
        titulo=d.get("titulo", ""),
        gatillo=d.get("gatillo", ""),
        fecha_deteccion=d.get("fecha_deteccion", ""),
        declarado_por=d.get("declarado_por", ""),
        delta=d.get("delta", {}),
        alcance_declarado=d.get("alcance_declarado", {}),
        magnitud_cualitativa=d.get("magnitud_cualitativa", ""),
    )


def _resolver_dominio(cambio: Cambio, fichas: Dict[str, Ficha]) -> str:
    """Dominio afectado: dominio mayoritario entre los parámetros del delta.

    Determinista: se itera el orden de declaración del delta (lista, no set) y,
    en caso de empate, gana el dominio del **último** parámetro declarado. Así
    CHG-DEMO-03 (P-CAP-001 + P-MEC-002) resuelve siempre a "mecanica",
    independiente del hash seed del proceso.
    """
    parametros_delta = list(dict.fromkeys(cambio.parametros_delta()))
    if not parametros_delta:
        return ""
    from src.extraccion import cargar_diccionario
    dicc = cargar_diccionario()
    conteo: Dict[str, int] = {}
    for cod in parametros_delta:
        dominio = dicc[cod].dominio if cod in dicc else ""
        if dominio:
            conteo[dominio] = conteo.get(dominio, 0) + 1
    if not conteo:
        return ""
    maximo = max(conteo.values())
    empatados = [d for d in conteo if conteo[d] == maximo]
    if len(empatados) > 1:
        for cod in reversed(parametros_delta):
            dominio = dicc[cod].dominio if cod in dicc else ""
            if dominio in empatados:
                return dominio
    return empatados[0]


class Motor:
    def __init__(
        self,
        fichas: Dict[str, Ficha],
        grafo: GrafoGobernanza,
        reglas_curadas: Optional[List[dict]] = None,
    ) -> None:
        self.fichas = fichas
        self.grafo = grafo
        self.dominios = cargar_dominios()
        self.taxonomia = cargar_taxonomia()
        self.reglas_genericas = cargar_reglas_genericas()
        self.reglas_curadas = reglas_curadas if reglas_curadas is not None else cargar_reglas_curadas()
        self.regla_idx = {r["id"]: r for r in self.reglas_curadas}

    def evaluar(self, cambio: Cambio) -> Evaluacion:
        dominio = _resolver_dominio(cambio, self.fichas)
        areas_alcance = set(cambio.areas_alcance())
        contratos_alcance = set(cambio.contratos_alcance())
        parametros_delta = set(cambio.parametros_delta())
        normas_delta = set(cambio.normas_delta())

        evaluacion = Evaluacion(change_id=cambio.change_id)
        estado: Dict[str, ResultadoDoc] = {}

        def _marcar(num: str, estado_nuevo: str, regla: str, ruta: List[str],
                    evidencia: str = "", seccion: str = "", grado: int = 1,
                    confianza: float = 1.0, sin_huella: bool = False) -> None:
            previo = estado.get(num)
            if previo is None or previo.estado == "FUERA":
                pass
            elif previo.estado == "REVISAR" and estado_nuevo == "DENTRO":
                pass
            if num not in estado or _jerarquia(estado_nuevo) > _jerarquia(estado[num].estado):
                fila = self._datos_doc(num)
                estado[num] = ResultadoDoc(
                    doc_number=num,
                    estado=estado_nuevo,
                    regla=regla,
                    grado=grado,
                    confianza=confianza,
                    ruta=ruta,
                    evidencia=evidencia,
                    seccion_evidencia=seccion,
                    sin_huella_textual=sin_huella,
                    notificacion_interfaz=False,
                    contrato=fila.get("contrato", ""),
                )

        def _datos(num: str) -> dict:
            return self._datos_doc(num)

        # ── 1. Reglas deterministas ──────────────────────────────────────
        primarias = set(self.dominios.get(dominio, {}).get("especialidades_primarias", []))
        for num, ficha in self.fichas.items():
            d = self._datos_doc(num)
            especialidad = d["especialidad"]
            tipo = d["tipo"]
            area = d["area"]

            # RT-5: CRD de especialidad primaria (los CRDs son transversales)
            if tipo == "CRD" and especialidad in primarias:
                _marcar(num, "DENTRO", "RT-5", [num],
                        evidencia=f"CRD de especialidad primaria {especialidad} del dominio {dominio}",
                        confianza=0.95)

            # RT-1: ESP/MCA de especialidad primaria dentro del área del alcance
            if tipo in TIPOS_PARAMETRO and especialidad in primarias and area in areas_alcance:
                _marcar(num, "DENTRO", "RT-1", [num],
                        evidencia=f"{especialidad} {tipo} en área {area} del alcance",
                        confianza=0.9)

            # RT-3: usa o define un parámetro del delta
            for p in ficha.parametros_definidos:
                if p["codigo"] in parametros_delta and area in areas_alcance:
                    _marcar(num, "DENTRO", "RT-3", [num],
                            evidencia=f"DEFINE {p['codigo']} «{p['termino_literal']}»",
                            seccion=p["seccion"], confianza=0.95)
            for p in ficha.parametros_usados:
                if p["codigo"] in parametros_delta and area in areas_alcance:
                    _marcar(num, "DENTRO", "RT-3", [num],
                            evidencia=f"USA {p['codigo']} «{p['termino_literal']}»",
                            seccion=p["seccion"], confianza=0.85)

            # RT-4: referencia una norma del delta (mismo alcance de área o CRD)
            if area in areas_alcance or tipo == "CRD":
                for n in ficha.normas_referenciadas:
                    if n["codigo"] in normas_delta:
                        _marcar(num, "DENTRO", "RT-4", [num],
                                evidencia=f"Referencia norma {n['codigo']}",
                                seccion=n.get("seccion", ""), confianza=0.85)

        # ── 2. Reglas curadas (RT-7-xxx) ─────────────────────────────────
        for regla in self.reglas_curadas:
            conds = regla.get("condiciones", {})
            if conds.get("dominio_afectado") != dominio:
                continue
            destino = conds.get("especialidad_destino")
            tipos = conds.get("tipo_destino_en", [])
            misma_area = conds.get("misma_area", False)
            salida = regla.get("salida", "DENTRO")
            for num, ficha in self.fichas.items():
                d = self._datos_doc(num)
                if destino and d["especialidad"] != destino:
                    continue
                if tipos and d["tipo"] not in tipos:
                    continue
                if misma_area and d["area"] not in areas_alcance:
                    continue
                _marcar(num, salida, regla["id"], [num],
                        evidencia=regla.get("nombre", regla["id"]),
                        grado=regla.get("grado_default", 1), confianza=0.9)

        # ── 3. Propagación por REFERENCIA (RT-6) a punto fijo ────────────
        por_visitar = [(num, 0, [num]) for num in list(estado.keys()) if estado[num].estado == "DENTRO"]
        visitados = set(estado.keys())
        while por_visitar:
            actual, saltos, ruta = por_visitar.pop(0)
            if saltos >= MAX_SALTOS:
                continue
            for hijo in self.grafo.documentos_que_referencian(actual):
                if hijo in visitados:
                    continue
                visitados.add(hijo)
                nueva_ruta = ruta + [hijo]
                grado = saltos + 1
                confianza = max(0.5, 0.9 - 0.1 * grado)
                _marcar(hijo, "DENTRO", "RT-6", nueva_ruta,
                        evidencia=f"Propagación por REFERENCIA (grado {grado})",
                        grado=grado, confianza=confianza, sin_huella=True)
                por_visitar.append((hijo, grado, nueva_ruta))

        # ── 4. El resto: FUERA con razón ─────────────────────────────────
        for num, ficha in self.fichas.items():
            if num in estado:
                continue
            d = self._datos_doc(num)
            estado[num] = ResultadoDoc(
                doc_number=num,
                estado="FUERA",
                regla="—",
                grado=0,
                confianza=0.0,
                ruta=[],
                evidencia=_razon_fuera(num, d, dominio, primarias, areas_alcance),
                sin_huella_textual=False,
                notificacion_interfaz=False,
                contrato=d["contrato"],
            )

        # ── 5. Cruces de contrato (RT-9) ─────────────────────────────────
        for num, r in estado.items():
            if r.estado in ("DENTRO", "REVISAR") and r.contrato not in contratos_alcance:
                r.notificacion_interfaz = True
                evaluacion.notificaciones_interfaz.append({
                    "doc_number": num,
                    "contrato": r.contrato,
                    "direccion": f"→ {r.contrato}",
                    "estado": r.estado,
                })

        evaluacion.resultados = list(estado.values())
        evaluacion.reglas_aplicadas = [
            {"id": r["id"], "nombre": r.get("nombre", r["id"]), "autor": r.get("autor", "")}
            for r in self.reglas_genericas + self.reglas_curadas
        ]
        return evaluacion

    def _datos_doc(self, num: str) -> dict:
        if not hasattr(self, "_registro"):
            import pandas as pd
            self._registro = pd.read_csv(os.path.join(ROOT, "corpus", "registro.csv")).set_index("doc_number")
        fila = self._registro.loc[num]
        return {
            "especialidad": fila["especialidad"],
            "tipo": fila["tipo"],
            "area": str(fila["area"]),
            "contrato": fila["contrato"],
            "titulo": fila["doc_title"],
        }


def _jerarquia(estado: str) -> int:
    return {"DENTRO": 2, "REVISAR": 1, "FUERA": 0}.get(estado, 0)


def _razon_fuera(num: str, d: dict, dominio: str, primarias: set, areas_alcance: set) -> str:
    partes = []
    if d["especialidad"] not in primarias:
        partes.append(f"{d['especialidad']} no es especialidad primaria del dominio {dominio}")
    if d["area"] not in (areas_alcance | {"0000"}):
        partes.append(f"área {d['area']} fuera del alcance")
    if not partes:
        partes.append("sin relación textual ni de referencia con el cambio")
    return "; ".join(partes)


def evaluar(change_id: str, fichas: Dict[str, Ficha], grafo: GrafoGobernanza,
            reglas_curadas: Optional[List[dict]] = None) -> Evaluacion:
    cambio = cargar_cambio(change_id)
    return Motor(fichas, grafo, reglas_curadas).evaluar(cambio)


if __name__ == "__main__":
    from src.extraccion import cargar_diccionario, extraer_fichas_corpus

    fichas = extraer_fichas_corpus()
    grafo = GrafoGobernanza()
    grafo.construir(fichas)
    for change_id in ["CHG-DEMO-01", "CHG-DEMO-02"]:
        ev = evaluar(change_id, fichas, grafo)
        print("=" * 50)
        print(change_id, ev.resumen())
        for r in sorted(ev.resultados, key=lambda r: r.doc_number):
            n = r.estado
            print(f"  {r.doc_number} [{n}] {r.regla} grado={r.grado}"
                  + (" INTERFAZ" if r.notificacion_interfaz else ""))
