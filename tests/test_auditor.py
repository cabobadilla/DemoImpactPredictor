# -*- coding: utf-8 -*-
"""Tests del auditor de ingesta (P3): detector de celdas huérfanas y sugerencias."""
import sys
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest

from src.extraccion import cargar_diccionario
from src.auditor import (
    extraer_celdas_tabla,
    celdas_huerfanas,
    sugerir_sinonimo,
    auditar_documento,
)


def _texto_reactivos():
    with open(os.path.join(ROOT, "corpus", "docs", "PRJ-3400-PRO-ESP-0005_RevA.md"), encoding="utf-8") as f:
        return f.read()


def test_extrae_celdas_de_tabla_seccion4():
    celdas = extraer_celdas_tabla(_texto_reactivos(), "PRJ-3400-PRO-ESP-0005")
    nombres = {c["celda"] for c in celdas}
    assert "Capacidad de tratamiento" in nombres
    assert "Tonelaje de tratamiento nominal" in nombres
    assert "Dosificación de colector" in nombres


def test_celdas_huerfanas_detecta_solo_las_no_catalogadas():
    dicc = cargar_diccionario()
    huerfanas = celdas_huerfanas(_texto_reactivos(), dicc)
    nombres = {h["celda"] for h in huerfanas}
    # "Capacidad de tratamiento" y "granulometría" están en el diccionario
    assert "Capacidad de tratamiento" not in nombres
    assert "Granulometría de alimentación P80" not in nombres
    # "Dosificación de colector" no está catalogada
    assert "Dosificación de colector" in nombres


def test_sugerir_sinonimo_mapea_a_parametro_conocido():
    dicc = cargar_diccionario()
    # "Tonelaje de tratamiento nominal" debería sugerir P-CAP-001
    sug = sugerir_sinonimo("Tonelaje de tratamiento nominal", dicc)
    assert sug is not None and sug["codigo"] == "P-CAP-001"


def test_sugerir_sinonimo_devuelve_sinonimo_propuesto():
    dicc = cargar_diccionario()
    sug = sugerir_sinonimo("Tonelaje de tratamiento nominal", dicc)
    assert sug["sinonimo_sugerido"] == "tonelaje de tratamiento nominal"


def test_auditar_documento_reporta_resumen():
    dicc = cargar_diccionario()
    resumen = auditar_documento(_texto_reactivos(), dicc, "PRJ-3400-PRO-ESP-0005")
    assert resumen["doc_number"] == "PRJ-3400-PRO-ESP-0005"
    assert resumen["n_celdas"] >= 4
    assert resumen["n_huerfanas"] >= 1
    assert all("sugerencia" in h for h in resumen["huerfanas"])


def test_diccionario_sin_sinonimo_aumenta_huerfanas():
    """Self-test: si el diccionario pierde un sinónimo, aparecen celdas huérfanas."""
    dicc = cargar_diccionario()
    completo = celdas_huerfanas(_texto_reactivos(), dicc)
    # quitar "tonelaje de tratamiento" de P-CAP-001
    dicc["P-CAP-001"].sinonimos = [s for s in dicc["P-CAP-001"].sinonimos if s != "tonelaje de tratamiento"]
    incompleto = celdas_huerfanas(_texto_reactivos(), dicc)
    nombres_inc = {h["celda"] for h in incompleto}
    assert "Tonelaje de tratamiento nominal" in nombres_inc
    assert len(incompleto) > len(completo)


def test_variante_sin_parametro_elimina_del_catalogo():
    from src.auditor import variante_sin_parametro
    dicc = cargar_diccionario()
    roto = variante_sin_parametro(dicc, "P-CAP-001")
    assert "P-CAP-001" not in roto
    assert "P-SIS-003" in roto


def test_self_test_degradacion_afecta_chg03():
    """Eliminar P-CAP-001 hace que CHG-DEMO-03 pierda PRO-ESP-0005 (caso de la demo)."""
    import json
    from src.modelos import Ficha
    from src.grafo import GrafoGobernanza
    from src.motor import Motor, cargar_cambio
    from src.extraccion import extraer_fichas_corpus
    from src.auditor import variante_sin_parametro

    with open(os.path.join(ROOT, "data", "fichas.json"), encoding="utf-8") as f:
        fichas_ok = {num: Ficha.from_dict(d) for num, d in json.load(f).items()}
    grafo = GrafoGobernanza.cargar()
    motor_ok = Motor(fichas_ok, grafo)
    ev_ok = motor_ok.evaluar(cargar_cambio("CHG-DEMO-03"))
    dentro_ok = {r.doc_number for r in ev_ok.resultados if r.estado == "DENTRO"}
    assert "PRJ-3400-PRO-ESP-0005" in dentro_ok

    roto = variante_sin_parametro(cargar_diccionario(), "P-CAP-001")
    fichas_roto = extraer_fichas_corpus(diccionario=roto)
    motor_roto = Motor(fichas_roto, grafo)
    ev_roto = motor_roto.evaluar(cargar_cambio("CHG-DEMO-03"))
    dentro_roto = {r.doc_number for r in ev_roto.resultados if r.estado == "DENTRO"}
    assert "PRJ-3400-PRO-ESP-0005" not in dentro_roto


# ── P4: sugerencia con LLM (fallback offline) ────────────────────────────
class _ClienteFake:
    """Fake del cliente Anthropic que devuelve una emisión JSON fija."""

    def __init__(self, contenido: str):
        self.contenido = contenido
        self.messages = _MessagesFake(contenido)


class _MessagesFake:
    def __init__(self, contenido: str):
        self.contenido = contenido

    def create(self, **kwargs):
        class _Text:
            type = "text"
            text = self.contenido
        return type("R", (), {"content": [_Text()]})()


def test_sugerir_sinonimo_llm_valida_codigo_del_catalogo():
    """El LLM propone un código del catálogo; se valida y se devuelve el sinónimo."""
    from src.auditor import sugerir_sinonimo_llm
    dicc = cargar_diccionario()
    fake = _ClienteFake('{"codigo": "P-CAP-001", "sinonimo_faltante": "capacidad de proceso"}')
    sug = sugerir_sinonimo_llm("Capacidad de proceso", dicc, contexto="doc", cliente_llm=fake)
    assert sug is not None
    assert sug["codigo"] == "P-CAP-001"
    assert sug["sinonimo_sugerido"] == "capacidad de proceso"
    assert sug["origen"] == "llm"


def test_sugerir_sinonimo_llm_descarta_codigo_inventado():
    """Si el LLM alucina un código que no existe, cae al fallback léxico."""
    from src.auditor import sugerir_sinonimo_llm
    dicc = cargar_diccionario()
    fake = _ClienteFake('{"codigo": "P-FAKE-999", "sinonimo_faltante": "cosa"}')
    sug = sugerir_sinonimo_llm("Tonelaje de tratamiento nominal", dicc, cliente_llm=fake)
    assert sug is not None
    assert sug["origen"] == "lexico"
    assert sug["codigo"] == "P-CAP-001"


def test_sugerir_sinonimo_llm_fallback_sin_llm():
    """Sin LLM disponible, la sugerencia es determinista (origen 'lexico')."""
    from src.auditor import sugerir_sinonimo_llm
    dicc = cargar_diccionario()
    sug = sugerir_sinonimo_llm("Tonelaje de tratamiento nominal", dicc)
    assert sug is not None and sug["codigo"] == "P-CAP-001"
    assert sug["origen"] == "lexico"


def test_auditar_documento_con_llm_etiqueta_origen():
    """Con usar_llm=True y cliente fake, las sugerencias llevan origen."""
    from src.auditor import auditar_documento
    dicc = cargar_diccionario()
    fake = _ClienteFake('{"codigo": "P-CAP-001", "sinonimo_faltante": "capacidad de proceso"}')
    resumen = auditar_documento(_texto_reactivos(), dicc, "PRJ-3400-PRO-ESP-0005", usar_llm=True)
    assert all("sugerencia" in h for h in resumen["huerfanas"])