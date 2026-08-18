# -*- coding: utf-8 -*-
"""Tests de src/agente.py.

Cubren el núcleo determinista (parser + validación + retrieval + plantilla) y
la envoltura LLM con cliente inyectado (sin red). El LLM nunca decide impacto:
solo traduce lenguaje natural a estructuras validadas contra el catálogo.
"""
from __future__ import annotations

import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.agente import (  # noqa: E402
    _buscar_docs_consulta,
    _parser_determinista,
    _plantilla_consulta,
    _validar_emision,
    consultar,
    explicar_detalle_narrativo,
    traducir_cambio,
)


# ── 1. Parser determinista (sin LLM) ──────────────────────────────────────
def test_parser_reconoce_coeficiente_sismico():
    """'sube el coeficiente sísmico' -> P-SIS-003 (dominio estructural)."""
    r = _parser_determinista("sube el coeficiente sísmico en el área 3400")
    assert "P-SIS-003" in r["parametros"]
    assert r["areas"] == ["3400"]


def test_parser_reconoce_norma():
    """'cambia NCh2369' -> norma NCh2369."""
    r = _parser_determinista("se actualiza la norma NCh2369")
    assert "NCh2369" in r["normas"]


def test_parser_reconoce_contrato():
    """'afecta al contrato C-02' -> contratos ['C-02']."""
    r = _parser_determinista("el cambio cruza al contrato C-02")
    assert r["contratos"] == ["C-02"]


def test_parser_sin_matches_no_alucina():
    """Texto sin parámetros ni normas -> listas vacías, no códigos inventados."""
    r = _parser_determinista("hola, ¿cómo está el clima?")
    assert r["parametros"] == []
    assert r["normas"] == []


# ── 2. Validación de la emisión del LLM ───────────────────────────────────
def test_validacion_acepta_codigos_validos():
    emision = {
        "parametros": [{"codigo": "P-SIS-003"}],
        "normas": [{"codigo": "NCh2369"}],
        "areas": ["3400"],
        "contratos": ["C-01"],
    }
    ok, no_rec = _validar_emision(emision)
    assert ok["parametros"] == ["P-SIS-003"]
    assert ok["normas"] == ["NCh2369"]
    assert no_rec == []


def test_validacion_rechaza_codigo_desconocido():
    """Códigos que no existen en el catálogo se descartan y se reportan."""
    emision = {"parametros": [{"codigo": "P-FAKE-999"}], "normas": [], "areas": [], "contratos": []}
    ok, no_rec = _validar_emision(emision)
    assert ok["parametros"] == []
    assert "P-FAKE-999" in no_rec


def test_validacion_rechaza_norma_falsa():
    emision = {"parametros": [], "normas": [{"codigo": "XYZ-9999"}], "areas": [], "contratos": []}
    ok, no_rec = _validar_emision(emision)
    assert ok["normas"] == []
    assert "XYZ-9999" in no_rec


def test_validacion_acota_area():
    emision = {"parametros": [], "normas": [], "areas": ["9999"], "contratos": ["C-09"]}
    ok, no_rec = _validar_emision(emision)
    assert ok["areas"] == []
    assert ok["contratos"] == []
    assert "9999" in no_rec and "C-09" in no_rec


# ── 3. traducir_cambio con cliente LLM inyectado ──────────────────────────
class _ClienteFake:
    """Cliente LLM determinista para tests (replica la forma del SDK Anthropic)."""

    def __init__(self, respuesta: str):
        self.messages = _MessagesFake(respuesta)


class _MessagesFake:
    def __init__(self, respuesta: str):
        self._respuesta = respuesta

    def create(self, **kwargs):
        return _RespuestaFake(self._respuesta)


class _RespuestaFake:
    def __init__(self, texto: str):
        self._texto = texto

    @property
    def content(self):
        return [_BloqueTextoFake(self._texto)]


class _BloqueTextoFake:
    def __init__(self, texto: str):
        self.type = "text"
        self.text = texto


def test_traducir_cambio_con_llm_devuelve_cambio():
    cliente = _ClienteFake(json.dumps({
        "parametros": [{"codigo": "P-SIS-003", "nombre_local": "coeficiente sísmico"}],
        "normas": [{"codigo": "NCh2369"}],
        "areas": ["3400"],
        "contratos": ["C-01"],
    }))
    r = traducir_cambio("sube el coeficiente sísmico", cliente_llm=cliente)
    assert r["origen"] == "llm"
    assert r["cambio"].parametros_delta() == ["P-SIS-003"]
    assert r["cambio"].normas_delta() == ["NCh2369"]
    assert r["no_reconocidos"] == []


def test_traducir_cambio_llm_emisio_invalida_cae_a_parser():
    """Si el LLM emite códigos desconocidos, la validación los descarta y el
    cambio resultante solo contiene lo validado (sin alucinaciones)."""
    cliente = _ClienteFake(json.dumps({
        "parametros": [{"codigo": "P-FAKE-999", "nombre_local": "invento"}],
        "normas": [],
        "areas": ["9999"],
        "contratos": [],
    }))
    r = traducir_cambio("coeficiente sísmico", cliente_llm=cliente)
    assert r["origen"] == "parser"  # emisión inválida → cae al parser determinista
    assert r["cambio"].parametros_delta() == ["P-SIS-003"]  # el parser sí lo capta
    assert "P-FAKE-999" in r["no_reconocidos"]


def test_traducir_cambio_sin_llm_usa_parser():
    """Sin API key (ni cliente), la traducción es determinista por parser."""
    r = traducir_cambio("sube el coeficiente sísmico")
    assert r["origen"] == "parser"
    assert "P-SIS-003" in r["cambio"].parametros_delta()


def test_traducir_cambio_parsea_geotecnico():
    r = traducir_cambio("baja la capacidad de soporte admisible")
    assert r["origen"] == "parser"
    assert r["cambio"].parametros_delta() == ["P-GEO-001"]


# ── 4. Consulta sobre el corpus (retrieval + plantilla) ───────────────────
def test_consulta_offline_devuelve_citas():
    r = consultar("¿qué documentos se refieren a la estructura de la nave de flotación?")
    assert r["origen"] == "plantilla"
    assert len(r["citas"]) > 0
    for c in r["citas"]:
        assert c.startswith("PRJ-")


def test_consulta_estructura_recupera_estructurales():
    docs = _buscar_docs_consulta("estructura de la concentradora")
    nums = {d["doc_number"] for d in docs}
    # Documentos estructurales de la nave de flotación deben aparecer
    assert "PRJ-3400-EST-MCA-0042" in nums
    assert "PRJ-3400-EST-PLA-0210" in nums
    assert len(nums & {"PRJ-3400-EST-ESP-0011", "PRJ-3400-EST-MCA-0042", "PRJ-3400-EST-PLA-0210"}) >= 1


def test_plantilla_cita_documentos():
    docs = _buscar_docs_consulta("coeficiente sísmico")
    respuesta = _plantilla_consulta("coeficiente sísmico", docs)
    assert any(d["doc_number"] in respuesta for d in docs)


def test_consulta_con_llm_inyectado():
    cliente = _ClienteFake("Los documentos estructurales de la nave son PRJ-3400-EST-MCA-0042.")
    r = consultar(
        "¿qué documentos se refieren a la estructura de la nave?",
        cliente_llm=cliente,
    )
    assert r["origen"] == "llm"
    assert len(r["citas"]) > 0


# ── 5. Explicación narrativa por documento ────────────────────────────────
def _resultado_demo():
    from src.modelos import ResultadoDoc

    return ResultadoDoc(
        doc_number="PRJ-3400-CIV-PLA-0231",
        estado="DENTRO",
        regla="RT-6",
        grado=3,
        confianza=0.8,
        ruta=["PRJ-0000-CIV-CRD-0001", "PRJ-3400-CIV-ESP-0021",
              "PRJ-3400-CIV-MCA-0055", "PRJ-3400-CIV-PLA-0231"],
        evidencia="Propagación por REFERENCIA (grado 3)",
        seccion_evidencia="",
        sin_huella_textual=True,
        notificacion_interfaz=False,
        contrato="C-01",
    )


def _resultado_fuera():
    from src.modelos import ResultadoDoc

    return ResultadoDoc(
        doc_number="PRJ-0000-AMB-FIL-0003",
        estado="FUERA",
        regla="—",
        grado=0,
        confianza=0.0,
        evidencia="AMB no es especialidad primaria del dominio estructural",
        sin_huella_textual=False,
        contrato="C-01",
    )


def test_explicar_detalle_fallback_determinista():
    """Sin LLM, la narrativa se construye por plantilla con la evidencia real."""
    r = _resultado_demo()
    texto = explicar_detalle_narrativo(r)
    assert texto  # no vacío
    assert r.doc_number in texto
    assert "RT-6" in texto
    assert "sin_huella" not in texto  # no debe filtrar el atributo interno


def test_explicar_detalle_fuera_menciona_razon():
    r = _resultado_fuera()
    texto = explicar_detalle_narrativo(r)
    assert texto
    assert "no" in texto.lower()  # explica por qué NO está impactado


def test_explicar_detalle_con_llm_inyectado():
    r = _resultado_demo()
    cliente = _ClienteFake("Este plano hereda el impacto por la cadena de gobernanza.")
    texto = explicar_detalle_narrativo(r, cliente_llm=cliente)
    assert texto  # la respuesta del LLM


def test_explicar_detalle_contiene_contexto_del_resultado():
    """El contexto entregado al LLM incluye la evidencia estructurada del motor."""
    r = _resultado_demo()
    captured = {}

    class _Captura(_MessagesFake):
        def create(self, **kwargs):
            captured["system"] = kwargs.get("system", "")
            return _RespuestaFake("respuesta")

    cliente = _ClienteFake("respuesta")
    cliente.messages = _Captura("respuesta")
    explicar_detalle_narrativo(r, cliente_llm=cliente)
    assert "PRJ-3400-CIV-PLA-0231" in captured["system"]
    assert "RT-6" in captured["system"]
    assert "sin_huella_textual" in captured["system"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))