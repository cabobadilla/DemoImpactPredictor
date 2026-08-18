# -*- coding: utf-8 -*-
"""Compuerta de verificación del corpus (V1–V7 de diseno_demo.md §3.9).

El script termina con código de salida 0 solo si las siete verificaciones
pasan. Se ejecuta con:  PYTHONPATH=. .venv/bin/python scripts/verificar_corpus.py
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata

import pandas as pd
import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RE_TERMINOS_SISMICOS = re.compile(r"sism|nch2369|amortiguamiento|corte basal|coeficiente")

# Docs 7–12 = EST-PLA-0210, CIV-PLA-0231, EST-MTO-0301, PIP-ESP-0031,
# PIP-PLA-0245, MEC-DTS-0118
DOCS_SIN_HUELLA = {
    "PRJ-3400-EST-PLA-0210",
    "PRJ-3400-CIV-PLA-0231",
    "PRJ-3400-EST-MTO-0301",
    "PRJ-3400-PIP-ESP-0031",
    "PRJ-3400-PIP-PLA-0245",
    "PRJ-3400-MEC-DTS-0118",
}
DOC_13 = "PRJ-0000-AMB-FIL-0003"

# Árbol esperado de §3.6: (doc, doc_referenciado). La arista documentada
# apunta del documento hoja al documento que referencia.
ARBOL_ESPERADO = {
    ("PRJ-3400-EST-ESP-0011", "PRJ-0000-EST-CRD-0001"),
    ("PRJ-3400-EST-MCA-0042", "PRJ-3400-EST-ESP-0011"),
    ("PRJ-3400-EST-MCA-0042", "PRJ-0000-EST-CRD-0001"),
    ("PRJ-3400-EST-PLA-0210", "PRJ-3400-EST-MCA-0042"),
    ("PRJ-3400-EST-MTO-0301", "PRJ-3400-EST-PLA-0210"),
    ("PRJ-0000-CIV-CRD-0001", "PRJ-0000-EST-CRD-0001"),
    ("PRJ-3400-CIV-ESP-0021", "PRJ-0000-CIV-CRD-0001"),
    ("PRJ-3400-CIV-MCA-0055", "PRJ-3400-CIV-ESP-0021"),
    ("PRJ-3400-CIV-MCA-0055", "PRJ-3400-GEO-MCA-0061"),
    ("PRJ-3400-CIV-MCA-0055", "PRJ-0000-CIV-CRD-0001"),
    ("PRJ-3400-CIV-PLA-0231", "PRJ-3400-CIV-MCA-0055"),
    ("PRJ-3400-PIP-PLA-0245", "PRJ-3400-PIP-ESP-0031"),
}


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto)
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").lower()


def _leer_docs() -> dict[str, str]:
    docs_dir = os.path.join(ROOT, "corpus", "docs")
    docs = {}
    for archivo in os.listdir(docs_dir):
        if not archivo.endswith(".md"):
            continue
        with open(os.path.join(docs_dir, archivo), encoding="utf-8") as f:
            docs[archivo] = f.read()
    return docs


def _leer_registro() -> pd.DataFrame:
    return pd.read_csv(os.path.join(ROOT, "corpus", "registro.csv"))


def _leer_diccionario() -> list[dict]:
    with open(os.path.join(ROOT, "config", "diccionario_parametros.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def v1(docs: dict[str, str], df: pd.DataFrame) -> bool:
    """Docs 7–12 sin formas léxicas del dominio sísmico."""
    ok = True
    for num in DOCS_SIN_HUELLA:
        fila = df[df["doc_number"] == num]
        if fila.empty:
            print(f"  [V1] {num}: no está en el registro")
            ok = False
            continue
        archivo = fila.iloc[0]["archivo"]
        if RE_TERMINOS_SISMICOS.search(_normalizar(docs[archivo])):
            print(f"  [V1] {num}: contiene términos sísmicos")
            ok = False
    print(f"V1 docs 7–12 sin huella sísmica: {'OK' if ok else 'FALLA'}")
    return ok


def v2(docs: dict[str, str]) -> bool:
    """Cada parámetro aparece con ≥3 formas distintas."""
    corpus = _normalizar(" ".join(docs.values()))
    ok = True
    for p in _leer_diccionario():
        formas = 0
        for sin in p["sinonimos"]:
            s = _normalizar(sin)
            if len(s) == 1:
                if re.search(r"(?<![\w-])" + re.escape(s) + r"(?![\w-])", corpus):
                    formas += 1
            elif s in corpus:
                formas += 1
        if formas < 3:
            print(f"  [V2] {p['codigo']}: solo {formas} formas")
            ok = False
    print(f"V2 ≥3 formas por parámetro: {'OK' if ok else 'FALLA'}")
    return ok


def v3(docs: dict[str, str]) -> bool:
    """≥2 parámetros con aparición solo en tabla (sin frase explicativa)."""
    # Patrón: sinónimo presente únicamente en una fila de tabla de la sección 4
    en_tabla = {}
    for archivo, texto in docs.items():
        en_seccion_4 = False
        en_tabla_doc = set()
        en_prosa_doc = set()
        seccion = "0"
        for linea in texto.splitlines():
            m = re.match(r"^##\s+(\d)\.", linea.strip())
            if m:
                seccion = m.group(1)
                continue
            if seccion != "4":
                continue
            en_seccion_4 = True
            for p in _leer_diccionario():
                for sin in p["sinonimos"]:
                    s = _normalizar(sin)
                    if len(s) == 1:
                        if re.search(r"(?<![\w-])" + re.escape(s) + r"(?![\w-])", _normalizar(linea)):
                            (en_tabla_doc if linea.strip().startswith("|") else en_prosa_doc).add(p["codigo"])
                    elif s in _normalizar(linea):
                        (en_tabla_doc if linea.strip().startswith("|") else en_prosa_doc).add(p["codigo"])
        if en_seccion_4:
            for cod in en_tabla_doc - en_prosa_doc:
                en_tabla.setdefault(cod, []).append(archivo)
    print(f"V3 parámetros solo en tabla: {dict(en_tabla)} -> {'OK' if len(en_tabla) >= 2 else 'FALLA'}")
    return len(en_tabla) >= 2


def v4(docs: dict[str, str], df: pd.DataFrame) -> bool:
    """Toda referencia apunta a un documento existente en el registro."""
    numeros = set(df["doc_number"])
    ok = True
    re_doc = re.compile(r"PRJ-\d{4}-[A-Z]{3}-[A-Z]{3}-\d{4}")
    for archivo, texto in docs.items():
        propios = {m.group(0) for m in re_doc.finditer(texto)}
        for num in propios:
            if num not in numeros:
                print(f"  [V4] {archivo}: referencia a {num} inexistente")
                ok = False
    print(f"V4 referencias íntegras: {'OK' if ok else 'FALLA'}")
    return ok


def v5(docs: dict[str, str], df: pd.DataFrame) -> bool:
    """El árbol de §3.6 está completo arista por arista."""
    re_doc = re.compile(r"PRJ-\d{4}-[A-Z]{3}-[A-Z]{3}-\d{4}")
    aristas = set()
    numeros = set(df["doc_number"])
    for archivo, texto in docs.items():
        num = re_doc.match(archivo)
        if not num:
            continue
        origen = num.group(0)
        for ref in re_doc.finditer(texto):
            destino = ref.group(0)
            if destino != origen and destino in numeros:
                aristas.add((origen, destino))
    faltan = ARBOL_ESPERADO - aristas
    extra = aristas - ARBOL_ESPERADO
    if faltan:
        print(f"  [V5] faltan: {sorted(faltan)}")
    if extra:
        print(f"  [V5] extra: {sorted(extra)}")
    print(f"V5 árbol completo: {'OK' if not faltan and not extra else 'FALLA'}")
    return not faltan and not extra


def v6(docs: dict[str, str], df: pd.DataFrame) -> bool:
    """Doc 13 con ≥3 menciones de sismo/sísmico."""
    fila = df[df["doc_number"] == DOC_13]
    archivo = fila.iloc[0]["archivo"]
    n = len(re.findall(r"sism", _normalizar(docs[archivo])))
    print(f"V6 doc 13 menciones sismo/sísmico: {n} -> {'OK' if n >= 3 else 'FALLA'}")
    return n >= 3


def v7() -> bool:
    """Búsqueda por palabra clave sobre CHG-DEMO-01 arroja recall ≤40%."""
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from baseline import buscar_palabra_clave  # noqa: E402

    resultados = buscar_palabra_clave("CHG-DEMO-01")
    encontrados = set(resultados["doc_number"])
    gt = pd.read_csv(os.path.join(ROOT, "corpus", "ground_truth.csv"))
    gt01 = gt[(gt["change_id"] == "CHG-DEMO-01") & (gt["estado_esperado"] == "DENTRO")]
    tp = len(encontrados & set(gt01["doc_number"]))
    recall = tp / len(gt01)
    fpos = len(encontrados) - tp
    perdidos = len(gt01) - tp
    print(f"V7 keyword: encontrados={len(encontrados)} tp={tp} fp={fpos} perdidos={perdidos} recall={recall:.0%}")
    print(f"   encontrados: {sorted(encontrados)}")
    ok = recall <= 0.40
    print(f"V7 recall ≤40%: {'OK' if ok else 'FALLA'}")
    return ok


def main() -> int:
    docs = _leer_docs()
    df = _leer_registro()
    checks = [
        v1(docs, df),
        v2(docs),
        v3(docs),
        v4(docs, df),
        v5(docs, df),
        v6(docs, df),
        v7(),
    ]
    print("-" * 40)
    if all(checks):
        print("VERIFICACIÓN DEL CORPUS: OK (V1–V7 pasan)")
        return 0
    print("VERIFICACIÓN DEL CORPUS: FALLA")
    return 1


if __name__ == "__main__":
    sys.exit(main())
