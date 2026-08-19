# -*- coding: utf-8 -*-
"""Tests del recorrido guiado wizard.py (5 pasos) y de las funciones nuevas.

AppTest: arranque (paso 1 verifica la base), precargar línea base → paso 3,
análisis incremental por capas (paso 4), aceptar + próximos pasos (paso 5),
cambio propio redactado por el agente y reinicio. Unit: búsquedas por delta/
consulta (baseline/semantica), próximos pasos (agente) y métricas sin ground
truth (ui_common).

Tests breves y puntuales: sin API (embeddings OpenAI y LLM neutralizados) para
evitar timeouts y llamadas de red en la suite.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pytest

streamlit = pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    """Sin API ni LLM en los tests: determinista, rápido y sin red."""
    import src.agente as ag
    import src.auditor as aud
    import src.semantica as sem

    monkeypatch.setattr(sem, "_openai_embedding", lambda *a, **k: None)
    monkeypatch.setattr(ag, "hay_llm", lambda: False)
    monkeypatch.setattr(aud, "hay_llm", lambda: False)


@pytest.fixture(autouse=True)
def _restaurar_data():
    """El flujo en vivo puede sobrescribir data/. Respalda y restaura la base."""
    import shutil

    data_dir = os.path.join(ROOT, "data")
    backup_dir = os.path.join(ROOT, "data", ".backup_tests")
    os.makedirs(backup_dir, exist_ok=True)
    for nombre in ("fichas.json", "grafo.json", "embeddings.db"):
        origen = os.path.join(data_dir, nombre)
        if os.path.exists(origen):
            shutil.copy2(origen, os.path.join(backup_dir, nombre))
    yield
    for nombre in ("fichas.json", "grafo.json", "embeddings.db"):
        origen = os.path.join(backup_dir, nombre)
        destino = os.path.join(data_dir, nombre)
        if os.path.exists(origen):
            shutil.copy2(origen, destino)
        elif os.path.exists(destino):
            os.remove(destino)


@pytest.fixture()
def at():
    app = AppTest.from_file(os.path.join(ROOT, "wizard.py"), default_timeout=90)
    app.run()
    return app


def _texto(at) -> str:
    return (
        "\n".join(h.value for h in at.header)
        + "\n" + "\n".join(sh.value for sh in at.subheader)
        + "\n" + "\n".join(m.value for m in at.markdown)
    )


# ── AppTest: recorrido feliz ─────────────────────────────────────────────
def test_arranque_paso1_verifica_base(at):
    assert not at.exception
    assert not at.tabs
    assert any(h.value.startswith("Paso 1") for h in at.header)
    assert at.dataframe, "debe haber listado de documentos"
    texto = _texto(at)
    assert "Verificar la base documental" in texto
    assert "Gestor de proyecto" in texto
    assert at.selectbox, "debe haber desplegable para ver el contenido de un documento"
    at.selectbox(key="sel_ver_doc").set_value("PRJ-0000-EST-CRD-0001")
    at.run()
    assert not at.exception
    assert any("Contenido completo de" in e.label for e in at.expander)


def test_sidebar_recorrido_y_reinicio(at):
    assert not at.exception
    etiquetas = [b.label for b in at.button]
    for num in ("1", "2", "3", "4", "5"):
        assert any(f"{num} ·" in t for t in etiquetas), f"falta paso {num} en el mapa"
    assert "Reiniciar demo" in etiquetas
    at.button(key="nav_3").click()
    at.run()
    assert any(h.value.startswith("Paso 4") for h in at.header)
    at.button(key="btn_reiniciar").click()
    at.run()
    assert not at.exception
    assert any(h.value.startswith("Paso 1") for h in at.header)


def test_precargar_linea_base_salta_a_paso3(at):
    at.button(key="nav_1").click()
    at.run()
    assert not at.exception
    assert any(h.value.startswith("Paso 2") for h in at.header)
    assert any("precomputada" in b.label for b in at.button)
    at.button(key="btn_precargar").click()
    at.run()
    assert not at.exception
    assert any(h.value.startswith("Paso 3") for h in at.header)
    assert at.radio, "debe haber selector de cambio"
    assert at.radio[0].value == "CHG-DEMO-01"


def test_paso2_diccionario_oculto_hasta_generar(at):
    titulo = "Diccionario de parámetros — el catálogo que gobierna la ingesta"
    at.button(key="nav_1").click()
    at.run()
    assert not at.exception
    assert all(sh.value != titulo for sh in at.subheader), (
        "el diccionario no debe verse antes de generarlo"
    )
    at.button(key="btn_diccionario").click()
    at.run()
    assert not at.exception
    assert any(sh.value == titulo for sh in at.subheader), (
        "el diccionario debe aparecer tras generarlo"
    )
    assert at.dataframe, "la tabla del diccionario debe verse tras generarlo"


def test_grafo_fullscreen_abre_dialog(at):
    """El botón del paso 2 abre el diálogo (chart nativo + zoom st.html) sin errores."""
    at.button(key="nav_1").click()
    at.run()
    at.button(key="btn_diccionario").click()
    at.run()
    at.button(key="btn_procesar").click()
    at.run()
    assert not at.exception
    at.button(key="btn_grafo_fullscreen").click()
    at.run()
    assert not at.exception
    assert at.button(key="btn_grafo_fullscreen").value, "el botón debe seguir existiendo"


def test_analisis_incremental_paso4(at):
    at.button(key="nav_1").click()
    at.run()
    at.button(key="btn_precargar").click()
    at.run()
    at.button(key="btn_siguiente").click()
    at.run()
    assert not at.exception
    assert any(h.value.startswith("Paso 4") for h in at.header)
    assert any("Ejecutar análisis" in b.label for b in at.button)
    at.button(key="btn_analizar").click()
    at.run()
    assert not at.exception
    texto = _texto(at)
    assert "Recall incremental" in texto
    assert "Nivel de impacto" in texto
    labels = [m.label for m in at.metric]
    assert "DENTRO" in labels and "FUERA" in labels
    assert any("Aceptar análisis" in b.label for b in at.button)


def test_cierre_acepta_y_propone_pasos(at):
    at.button(key="nav_1").click()
    at.run()
    at.button(key="btn_precargar").click()
    at.run()
    at.button(key="btn_siguiente").click()
    at.run()
    at.button(key="btn_analizar").click()
    at.run()
    at.button(key="btn_aceptar").click()
    at.run()
    assert not at.exception
    assert any(h.value.startswith("Paso 5") for h in at.header)
    assert "Análisis aceptado" in _texto(at)
    at.button(key="btn_pasos").click()
    at.run()
    assert not at.exception
    texto = _texto(at)
    assert "plantilla determinista" in texto
    assert any(m.value.strip().startswith("1.") for m in at.markdown)


def test_cambio_propio_redactado_y_analizado(at):
    at.button(key="nav_1").click()
    at.run()
    at.button(key="btn_precargar").click()
    at.run()
    assert any(h.value.startswith("Paso 3") for h in at.header)
    at.radio(key="radio_cambio").set_value("CUSTOM")
    at.run()
    btn = at.button(key="btn_redactar")
    assert btn, "el botón de redactar debe estar siempre activo (la IA redacta)"
    assert not btn.disabled
    at.text_area(key="texto_cambio").set_value("sube el coeficiente sísmico en el área 3400")
    at.button(key="btn_redactar").click()
    at.run()
    assert not at.exception
    assert "Cambio redactado" in _texto(at)
    assert at.json, "debe mostrarse el cambio redactado como JSON"
    assert any("P-SIS-003" in str(j.value) for j in at.json)
    assert any(b.label.startswith("✔ Usar este cambio") for b in at.button)
    at.button(key="btn_usar_cambio").click()
    at.run()
    assert any(h.value.startswith("Paso 4") for h in at.header)
    at.button(key="btn_analizar").click()
    at.run()
    assert not at.exception
    assert "Recall incremental" in _texto(at)
    assert "Nivel de impacto" in _texto(at)
    # Cambio propio no tiene ground truth: el recall de cada capa es n/d
    recalls = [m for m in at.metric if m.label == "Recall"]
    assert recalls and all(m.value == "n/d" for m in recalls)


def test_cambio_propio_sin_redactar_avisa_en_paso4(at):
    """CUSTOM sin traducción no debe lanzar FileNotFoundError (regresión)."""
    at.button(key="nav_1").click()
    at.run()
    at.button(key="btn_precargar").click()
    at.run()
    assert any(h.value.startswith("Paso 3") for h in at.header)
    at.radio(key="radio_cambio").set_value("CUSTOM")
    at.run()
    at.button(key="btn_siguiente").click()
    at.run()
    assert not at.exception
    assert any(h.value.startswith("Paso 4") for h in at.header)
    assert any("no hay un cambio propio redactado" in w.value for w in at.warning)


# ── Unit: funciones nuevas del backend ───────────────────────────────────
def test_baseline_palabra_clave_delta():
    from src.baseline import buscar_palabra_clave_delta

    delta = {"parametros": [{"codigo": "P-SIS-003", "nombre_local": "Coeficiente sísmico"}], "normas": []}
    docs = set(buscar_palabra_clave_delta(delta)["doc_number"])
    assert docs, "delta con parámetro conocido debe encontrar documentos"
    assert "PRJ-0000-EST-CRD-0001" in docs

    vacio = {"parametros": [], "normas": []}
    assert len(buscar_palabra_clave_delta(vacio)) == 0


def test_baseline_semantica_query_offline():
    from src.baseline import buscar_semantica_query

    r = buscar_semantica_query("coeficiente sísmico", top_k=8)
    assert {"doc_number", "modelo"} <= set(r)
    assert r["modelo"] == "tfidf"
    assert 0 < len(r["doc_number"]) <= 8


def test_semantica_texto_dict():
    from src.semantica import buscar_semantica_texto

    r = buscar_semantica_texto("capacidad de tratamiento", top_k=5, usar_api=False)
    assert set(r) == {"doc_number", "similitud", "modelo"}
    assert len(r["doc_number"]) == 5


def test_agente_proponer_pasos_plantilla():
    from src.agente import proponer_proximos_pasos
    from src.motor import cargar_cambio
    from src.ui_common import evaluar_motor

    ev = evaluar_motor("CHG-DEMO-01")
    prop = proponer_proximos_pasos(ev, cargar_cambio("CHG-DEMO-01"))
    assert prop["origen"] == "plantilla"
    assert 3 <= len(prop["pasos"]) <= 5
    assert all(len(p) > 10 for p in prop["pasos"])


def test_agente_proponer_pasos_llm():
    import src.agente as ag
    from src.motor import cargar_cambio
    from src.ui_common import evaluar_motor

    class _Bloque:
        type = "text"

        def __init__(self, texto):
            self.text = texto

    class _Messages:
        def create(self, **kwargs):
            return type("R", (), {"content": [_Bloque(
                "Ratificar el cambio con el ingeniero responsable.\n"
                "Coordinar la revisión de los documentos impactados.\n"
                "Notificar las interfaces hacia C-02."
            )]})()

    class _FakeCliente:
        def __init__(self):
            self.messages = _Messages()

    ev = evaluar_motor("CHG-DEMO-01")
    prop = ag.proponer_proximos_pasos(ev, cargar_cambio("CHG-DEMO-01"), cliente_llm=_FakeCliente())
    assert prop["origen"] == "llm"
    assert len(prop["pasos"]) == 3
    assert "Ratificar" in prop["pasos"][0]


def test_metricas_metodo_sin_ground_truth():
    from src.ui_common import metricas_metodo

    m = metricas_metodo("NL-AGENTE", ["PRJ-0000-EST-CRD-0001"])
    assert m["recall"] is None
    assert m["precision"] is not None


def test_resolver_dominio_es_determinista():
    """CHG-DEMO-03 (empate capacidad/mecanica) debe resolver siempre a mecanica,
    sin depender del hash seed del proceso (regresión de la flakiness de tests)."""
    from src.extraccion import cargar_diccionario
    from src.motor import _resolver_dominio, cargar_cambio

    cambio = cargar_cambio("CHG-DEMO-03")
    fichas = {num: None for num in ["PRJ-3400-PRO-ESP-0005", "PRJ-3400-MEC-DTS-0118"]}
    resultados = {_resolver_dominio(cambio, fichas) for _ in range(5)}
    assert resultados == {"mecanica"}
    assert "P-CAP-001" in cargar_diccionario()