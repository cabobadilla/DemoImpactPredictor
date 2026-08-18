#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Genera el corpus sintético de 30 documentos + registro + ground truth + cambios.

El ground truth y la verificación (sin_huella / arbol_esperado) se declaran en
`corpus/manifiesto.yaml`: este script solo lo materializa en CSV y archivos.
"""
import csv
import os
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

CORPUS_DIR = os.path.join(ROOT, "corpus")
DOCS_DIR = os.path.join(CORPUS_DIR, "docs")
CAMBIOS_DIR = os.path.join(CORPUS_DIR, "cambios")

DOCS = [
    #  num              título                                 area  esp tipo contrato rev
    ("PRJ-0000-EST-CRD-0001", "Criterios de Diseño Estructural", "0000", "EST", "CRD", "C-01", "A"),
    ("PRJ-0000-CIV-CRD-0001", "Criterios de Diseño Civil", "0000", "CIV", "CRD", "C-01", "A"),
    ("PRJ-3400-EST-ESP-0011", "Especificación de Estructuras de Acero", "3400", "EST", "ESP", "C-01", "A"),
    ("PRJ-3400-CIV-ESP-0021", "Especificación de Hormigones y Fundaciones", "3400", "CIV", "ESP", "C-01", "A"),
    ("PRJ-3400-EST-MCA-0042", "Memoria de Cálculo Nave de Flotación", "3400", "EST", "MCA", "C-01", "A"),
    ("PRJ-3400-CIV-MCA-0055", "Memoria de Cálculo Fundaciones de Celdas", "3400", "CIV", "MCA", "C-01", "A"),
    ("PRJ-3400-EST-PLA-0210", "Plano Estructural Nave de Flotación", "3400", "EST", "PLA", "C-01", "A"),
    ("PRJ-3400-CIV-PLA-0231", "Plano de Fundaciones de Celdas", "3400", "CIV", "PLA", "C-01", "A"),
    ("PRJ-3400-EST-MTO-0301", "Cubicación de Acero Estructural", "3400", "EST", "MTO", "C-01", "A"),
    ("PRJ-3400-PIP-ESP-0031", "Especificación de Soportería de Piping", "3400", "PIP", "ESP", "C-02", "A"),
    ("PRJ-3400-PIP-PLA-0245", "Plano Isométrico Línea de Pulpa", "3400", "PIP", "PLA", "C-02", "A"),
    ("PRJ-3400-MEC-DTS-0118", "Datasheet Celda de Flotación FL-001", "3400", "MEC", "DTS", "C-02", "A"),
    ("PRJ-0000-AMB-FIL-0003", "Filosofía de Riesgos y Emergencias", "0000", "AMB", "FIL", "C-01", "A"),
    ("PRJ-3400-PRO-ESP-0005", "Especificación de Reactivos de Flotación", "3400", "PRO", "ESP", "C-02", "A"),
    ("PRJ-3500-EST-MCA-0080", "Memoria de Cálculo Estructuras Espesadores", "3500", "EST", "MCA", "C-01", "A"),
    ("PRJ-3400-GEO-MCA-0061", "Informe Geotécnico Sector Flotación", "3400", "GEO", "MCA", "C-01", "A"),
    # ── Frente eléctrico (ELE) ──
    ("PRJ-3400-ELE-CRD-0002", "Criterios de Diseño Eléctrico", "3400", "ELE", "CRD", "C-01", "A"),
    ("PRJ-3400-ELE-ESP-0012", "Especificación de Instalaciones Eléctricas", "3400", "ELE", "ESP", "C-01", "A"),
    ("PRJ-3400-ELE-MCA-0043", "Memoria de Cálculo Bandejas Eléctricas", "3400", "ELE", "MCA", "C-01", "A"),
    ("PRJ-3400-ELE-PLA-0211", "Plano de Bandejas Eléctricas", "3400", "ELE", "PLA", "C-01", "A"),
    ("PRJ-3500-ELE-MCA-0081", "Memoria de Cálculo Eléctrica Espesadores", "3500", "ELE", "MCA", "C-01", "A"),
    # ── Frente hidráulico (HID) ──
    ("PRJ-3400-HID-CRD-0003", "Criterios de Diseño Hidráulico", "3400", "HID", "CRD", "C-01", "A"),
    ("PRJ-3400-HID-ESP-0013", "Especificación de Agua y Bombeo", "3400", "HID", "ESP", "C-01", "A"),
    ("PRJ-3400-HID-MCA-0044", "Memoria de Cálculo Red de Agua", "3400", "HID", "MCA", "C-01", "A"),
    ("PRJ-3400-HID-PLA-0212", "Plano de Redes de Agua", "3400", "HID", "PLA", "C-01", "A"),
    ("PRJ-3400-MEC-DTS-0119", "Datasheet Bomba de Pulpa P-101", "3400", "MEC", "DTS", "C-02", "A"),
    # ── Estructuras asociadas a los nuevos frentes (EST) ──
    ("PRJ-3400-EST-ESP-0008", "Especificación de Fundaciones de Bandejas Eléctricas", "3400", "EST", "ESP", "C-01", "A"),
    ("PRJ-3400-EST-MCA-0045", "Memoria de Cálculo Fundaciones de Bandejas", "3400", "EST", "MCA", "C-01", "A"),
    ("PRJ-3400-EST-PLA-0213", "Plano de Fundaciones de Bandejas Eléctricas", "3400", "EST", "PLA", "C-01", "A"),
    ("PRJ-3400-EST-MTO-0302", "Cubicación de Hormigón de Fundaciones", "3400", "EST", "MTO", "C-01", "A"),
]

AREAS = {"3400": "3400 — Flotación", "3500": "3500 — Espesadores", "0000": "0000 — Transversal"}
ESP = {"EST": "EST — Estructuras", "CIV": "CIV — Civil", "GEO": "GEO — Geotecnia",
       "PIP": "PIP — Piping", "MEC": "MEC — Mecánica", "PRO": "PRO — Procesos", "AMB": "AMB — Ambiental",
       "ELE": "ELE — Eléctrica", "HID": "HID — Hidráulica"}
TIPO = {"CRD": "Criterio de Diseño", "ESP": "Especificación", "MCA": "Memoria de Cálculo",
        "PLA": "Plano", "MTO": "Cubicación", "DTS": "Datasheet", "FIL": "Filosofía"}


def plantilla(num, titulo, area, esp, tipo, contrato, rev, fecha, cuerpo_secciones):
    """Construye el markdown completo a partir de las secciones 2..6."""
    rows = [
        "# " + titulo,
        "",
        "| Campo | Valor |",
        "|---|---|",
        "| Número | %s |" % num,
        "| Revisión | %s |" % rev,
        "| Área | %s |" % AREAS[area],
        "| Especialidad | %s |" % ESP[esp],
        "| Contrato | %s |" % contrato,
        "| Fecha | %s |" % fecha,
        "",
        "## 1. Registro de revisiones",
        "| Rev | Fecha | Descripción | Autor |",
        "|---|---|---|---|",
        "| %s | %s | Emisión para revisión | — |" % (rev, fecha),
        "",
    ]
    for sec in cuerpo_secciones:
        rows.append(sec)
    rows.append("")
    return "\n".join(rows)


def S2(texto):
    return "## 2. Objeto y alcance\n\n" + texto


def S3(items):
    lineas = "\n".join("- " + i for i in items)
    return "## 3. Documentos y normas de referencia\n\n" + lineas


def S4(*lineas):
    return "## 4. Bases y parámetros de diseño\n\n" + "\n".join(lineas)


def S5(texto):
    return "## 5. Desarrollo\n\n" + texto


def S6(*lineas):
    return "## 6. Resultados y cantidades\n\n" + "\n".join(lineas)


def build_all():
    os.makedirs(DOCS_DIR, exist_ok=True)
    os.makedirs(CAMBIOS_DIR, exist_ok=True)

    docs = {}

    # ── 1. EST-CRD-0001 ── Raíz. Define P-SIS-003, P-SIS-005 ──
    docs["PRJ-0000-EST-CRD-0001"] = plantilla(
        "PRJ-0000-EST-CRD-0001", "Criterios de Diseño Estructural", "0000", "EST", "CRD", "C-01", "A", "2025-11-10",
        [
            S2(
                "Este criterio establece las bases de diseño estructural para todas las unidades del proyecto, "
                "incluida el área de flotación (3400). Aplica a estructuras de acero y de hormigón armado, y "
                "define las combinaciones de carga, los parámetros sísmicos y las calidades de material mínimas.\n\n"
                "Es el documento raíz de la cadena de gobernanza estructural: toda especificación, memoria de "
                "cálculo y plano de las especialidades EST y CIV referencia este criterio."
            ),
            S3([
                "NCh2369:2003 — Diseño sísmico de estructuras e instalaciones industriales",
                "NCh433:1996 — Diseño sísmico de edificios",
                "AISC 360-16 — Specification for Structural Steel Buildings",
            ]),
            S4(
                "Los parámetros de diseño adoptados para todas las áreas son los siguientes:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Coeficiente sísmico C = 0,28 | 0,28 | adimensional |",
                "| Razón de amortiguamiento crítico ξ = 5% | 0,05 | adimensional |",
                "| Calidad de acero A572 Gr.50 | — | — |",
                "| Peso unitario del hormigón | 24 | kN/m³ |",
                ""
            ),
            S5(
                "Las combinaciones de carga siguen lo dispuesto en NCh2369:2003. Para la zona sísmica 3 con "
                "suelo tipo II, el coeficiente sísmico de la estructura base es C = 0,28. La razón de "
                "amortiguamiento adoptada es la razón de amortiguamiento crítico de 5% para estructuras de acero.\n\n"
                "Se verifica el límite de deriva entre pisos y el control del cortante basal en cada eje."
            ),
            S6(
                "Tabla resumen de coeficientes por zona sísmica, material y sistema estructural. "
                "Verificado contra NCh2369:2003."
            ),
        ],
    )

    # ── 2. CIV-CRD-0001 ── Raíz. Usa P-SIS-003 y P-GEO-001 ──
    docs["PRJ-0000-CIV-CRD-0001"] = plantilla(
        "PRJ-0000-CIV-CRD-0001", "Criterios de Diseño Civil", "0000", "CIV", "CRD", "C-01", "A", "2025-11-11",
        [
            S2(
                "Este criterio define las bases de diseño civil: fundaciones, hormigones, excavaciones y "
                "rellenos para todas las unidades del proyecto. Complementa al Criterio de Diseño Estructural "
                "y adopta sus parámetros de carga."
            ),
            S3([
                "PRJ-0000-EST-CRD-0001 — Criterios de Diseño Estructural",
                "NCh1537 — Cargas permanentes y sobrecargas de uso",
            ]),
            S4(
                "Las combinaciones de carga se adoptan del Criterio de Diseño Estructural de referencia, "
                "incluyendo la combinación con el parámetro C de carga sísmica definido en el criterio estructural.\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Presión de contacto admisible del suelo | 350 | kPa |",
                "| Tensión admisible de fundación | 350 | kPa |",
                "| Resistencia característica a compresión del hormigón f'c | 30 | MPa |",
                ""
            ),
            S5(
                "Las fundaciones de los equipos de flotación se diseñan para la combinación de cargas que "
                "incluye el término C de carga sísmica. Se verifica el asentamiento diferencial y la presión "
                "de contacto contra la tensión admisible de fundación."
            ),
            S6("Checklist de criterios civiles aplicables por área del proyecto."),
        ],
    )

    # ── 3. EST-ESP-0011 ── Mención explícita ──
    docs["PRJ-3400-EST-ESP-0011"] = plantilla(
        "PRJ-3400-EST-ESP-0011", "Especificación de Estructuras de Acero", "3400", "EST", "ESP", "C-01", "A", "2025-11-15",
        [
            S2(
                "Esta especificación fija los requisitos de materiales, fabricación y montaje de las estructuras "
                "de acero del área de flotación (nave de flotación, pasarelas y soporterías metálicas)."
            ),
            S3([
                "PRJ-0000-EST-CRD-0001 — Criterios de Diseño Estructural",
                "AISC 360-16 — Specification for Structural Steel Buildings",
                "AWS D1.1 — Structural Welding Code",
            ]),
            S4(
                "El diseño sísmico de la nave se realiza con el coeficiente de corte basal definido en el "
                "criterio estructural. Se especifican las siguientes calidades:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Grado de acero | A572 Gr.50 | — |",
                "| Coeficiente de corte basal | 0,28 | adimensional |",
                ""
            ),
            S5(
                "Todas las uniones se diseñan según AISC 360-16. Las soldaduras deben cumplir AWS D1.1. "
                "Los pernos de anclaje de la nave se montan con plantillas de precisión."
            ),
            S6("Resumen de perfiles de acero suministrados en el área 3400."),
        ],
    )

    # ── 4. CIV-ESP-0021 ── Sin mención sísmica; impacto por carga ──
    docs["PRJ-3400-CIV-ESP-0021"] = plantilla(
        "PRJ-3400-CIV-ESP-0021", "Especificación de Hormigones y Fundaciones", "3400", "CIV", "ESP", "C-01", "A", "2025-11-16",
        [
            S2(
                "Esta especificación establece los requisitos de hormigones, armaduras y ejecución de "
                "fundaciones para el área de flotación. Aplica a las celdas de flotación, sus pedestales "
                "y las losas de servicio."
            ),
            S3([
                "PRJ-0000-CIV-CRD-0001 — Criterios de Diseño Civil",
                "ACI 318-19 — Building Code Requirements for Structural Concrete",
            ]),
            S4(
                "Las fundaciones se diseñan contra la tensión admisible de fundación del suelo del sector "
                "flotación y las cargas gravitacionales de los equipos:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Tensión admisible de fundación | 3,5 | kg/cm² |",
                "| Resistencia del hormigón f'c | 30 | MPa |",
                "| Recubrimiento mínimo | 75 | mm |",
                ""
            ),
            S5(
                "Se exige control de calidad del hormigón mediante ensayos de probetas. Las armaduras "
                "cumplen con los recubrimientos de la tabla anterior para ambiente industrial."
            ),
            S6("Tabla de volúmenes de hormigón por tipo de fundación."),
        ],
    )

    # ── 5. EST-MCA-0042 ── Parámetro solo en tabla ──
    docs["PRJ-3400-EST-MCA-0042"] = plantilla(
        "PRJ-3400-EST-MCA-0042", "Memoria de Cálculo Nave de Flotación", "3400", "EST", "MCA", "C-01", "A", "2025-11-20",
        [
            S2(
                "Memoria de cálculo del pórtico principal de la nave de flotación del área 3400. "
                "Se modela la estructura en el programa estructural y se verifican los estados límite "
                "de resistencia y servicio."
            ),
            S3([
                "PRJ-3400-EST-ESP-0011 — Especificación de Estructuras de Acero",
                "PRJ-0000-EST-CRD-0001 — Criterios de Diseño Estructural",
                "NCh2369:2003 — Diseño sísmico de estructuras e instalaciones industriales",
            ]),
            S4(
                "Las combinaciones de carga consideradas para el pórtico son las siguientes:\n\n"
                "| Combinación | D | L | C | ξ |",
                "|---|---|---|---|---|",
                "| U1 = 1,4·D + 1,6·L | 1,4 | 1,6 | — | — |",
                "| U2 = 1,2·D + 1,2·L + 1,4·C | 1,2 | 1,2 | 1,4 | — |",
                "| U3 = 1,2·D + 1,2·L + 1,2·C + 1,0·S | 1,2 | 1,2 | 1,2 | — |",
                "| Verificación dinámica modal | — | — | — | 0,05 |",
                ""
            ),
            S5(
                "Se evalúa el pórtico bajo las combinaciones indicadas. La combinación U2 domina el diseño "
                "de las columnas y la viga carril. La verificación dinámica modal utiliza el valor de la "
                "tabla para el amortiguamiento del sistema."
            ),
            S6("Factores de utilización de perfiles, deflexiones y derivas verificadas."),
        ],
    )

    # ── 6. CIV-MCA-0055 ── Nodo de convergencia de ambos cambios ──
    docs["PRJ-3400-CIV-MCA-0055"] = plantilla(
        "PRJ-3400-CIV-MCA-0055", "Memoria de Cálculo Fundaciones de Celdas", "3400", "CIV", "MCA", "C-01", "A", "2025-11-22",
        [
            S2(
                "Memoria de cálculo de las fundaciones de las celdas de flotación FL-001 a FL-008. "
                "Se verifican las presiones de contacto bajo las cargas de los equipos."
            ),
            S3([
                "PRJ-3400-CIV-ESP-0021 — Especificación de Hormigones y Fundaciones",
                "PRJ-3400-GEO-MCA-0061 — Informe Geotécnico Sector Flotación",
                "PRJ-0000-CIV-CRD-0001 — Criterios de Diseño Civil",
            ]),
            S4(
                "Las verificaciones de fundaciones se resumen en la siguiente tabla:\n\n"
                "| Fundación | q_adm (kPa) | Presión actuante (kPa) | Verificación |",
                "|---|---|---|---|",
                "| F-1 (FL-001) | 350 | 287 | OK |",
                "| F-2 (FL-002) | 350 | 291 | OK |",
                "| F-3 (FL-003) | 350 | 295 | OK |",
                ""
            ),
            S5(
                "Las cargas de los equipos se combinan con el término de carga definido en el "
                "criterio estructural de referencia. La presión actuante se compara contra la capacidad "
                "de soporte admisible del informe geotécnico."
            ),
            S6("Tabla de dimensiones de fundaciones y volumen de hormigón."),
        ],
    )

    # ── 7. EST-PLA-0210 ── ★ Herencia sin huella textual ──
    docs["PRJ-3400-EST-PLA-0210"] = plantilla(
        "PRJ-3400-EST-PLA-0210", "Plano Estructural Nave de Flotación", "3400", "EST", "PLA", "C-01", "A", "2025-12-01",
        [
            S2(
                "Plano de planta y elevaciones de la estructura principal de la nave de flotación. "
                "Incluye ejes, niveles y nomenclatura de láminas."
            ),
            S3([
                "PRJ-3400-EST-MCA-0042 — Memoria de Cálculo Nave de Flotación",
            ]),
            S4(
                "Notas generales del plano:\n\n"
                "1. Calidad del acero: A572 Gr.50.\n"
                "2. Tolerancia de montaje: ±5 mm en ejes.\n"
                "3. Calidades de soldadura según AWS D1.1.\n"
                "4. Ver láminas EST-0210-A, EST-0210-B y EST-0210-C.\n\n"
                "Secciones y elevaciones referidas a la memoria de cálculo indicada."
            ),
            S5(
                "El plano reproduce las secciones modeladas en la memoria de cálculo. "
                "Las dimensiones principales se muestran en los cortes A-A y B-B."
            ),
            S6("Listado de láminas y cuadro de materiales."),
        ],
    )

    # ── 8. CIV-PLA-0231 ── ★ Herencia sin huella textual ──
    docs["PRJ-3400-CIV-PLA-0231"] = plantilla(
        "PRJ-3400-CIV-PLA-0231", "Plano de Fundaciones de Celdas", "3400", "CIV", "PLA", "C-01", "A", "2025-12-02",
        [
            S2(
                "Plano de planta de las fundaciones de las celdas de flotación, con ejes, niveles "
                "y detalles de armadura."
            ),
            S3([
                "PRJ-3400-CIV-MCA-0055 — Memoria de Cálculo Fundaciones de Celdas",
            ]),
            S4(
                "Notas generales del plano:\n\n"
                "1. Hormigón f'c = 30 MPa.\n"
                "2. Acero de refuerzo G60.\n"
                "3. Recubrimiento mínimo 75 mm.\n"
                "4. Ver detalles D1, D2 y D3.\n\n"
                "Las dimensiones de cada fundación corresponden a la memoria de cálculo indicada."
            ),
            S5("Detalles de armadura de las fundaciones F-1 a F-8."),
            S6("Cuadro de cantidades de hormigón y acero por fundación."),
        ],
    )

    # ── 9. EST-MTO-0301 ── ★ Hoja del árbol, 4 saltos ──
    docs["PRJ-3400-EST-MTO-0301"] = plantilla(
        "PRJ-3400-EST-MTO-0301", "Cubicación de Acero Estructural", "3400", "EST", "MTO", "C-01", "A", "2025-12-05",
        [
            S2(
                "Cubicación de acero estructural para la nave de flotación y sus estructuras asociadas. "
                "Contiene únicamente cantidades por perfil."
            ),
            S3([
                "PRJ-3400-EST-PLA-0210 — Plano Estructural Nave de Flotación",
            ]),
            S4(
                "La cubicación se elabora a partir del plano estructural de referencia."
            ),
            S5(
                "Se listan los perfiles, longitudes y pesos unitarios."
            ),
            S6(
                "| Partida | Perfil | Longitud (m) | Peso (t) |",
                "|---|---|---|---|",
                "| 1 | HEA 300 | 240 | 23,5 |",
                "| 2 | HEA 200 | 180 | 12,1 |",
                "| 3 | IPE 240 | 320 | 14,4 |",
                "| 4 | L 80x80x8 | 520 | 5,0 |",
                "| 5 | Tubo 168x5 | 160 | 3,2 |",
                ""
            ),
        ],
    )

    # ── 10. PIP-ESP-0031 ── ★ Segunda ola + cruce de contrato ──
    docs["PRJ-3400-PIP-ESP-0031"] = plantilla(
        "PRJ-3400-PIP-ESP-0031", "Especificación de Soportería de Piping", "3400", "PIP", "ESP", "C-02", "A", "2025-12-08",
        [
            S2(
                "Esta especificación define los criterios de soportería de las líneas de pulpa y reactivos "
                "del área de flotación: tipos de soporte, separación entre apoyos y cargas admisibles."
            ),
            S3([
                "ASME B31.3 — Process Piping",
            ]),
            S4(
                "Los soportes de piping se diseñan según los siguientes criterios:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Separación entre soportes (líneas 4\") | 6,0 | m |",
                "| Espaciamiento de soportes (líneas 2\") | 4,5 | m |",
                "| Distancia entre apoyos (colectores) | 7,5 | m |",
                "| Carga vertical máxima por soporte | 15 | kN |",
                ""
            ),
            S5(
                "Se consideran los soportes tipo S-1 (estructura) y S-2 (suelo). Los soportes se "
                "dimensionan para las cargas de la tabla sin sobrepasar la separación entre soportes."
            ),
            S6("Listado de soportes por línea y cantidad."),
        ],
    )

    # ── 11. PIP-PLA-0245 ── ★ Herencia + cruce de contrato ──
    docs["PRJ-3400-PIP-PLA-0245"] = plantilla(
        "PRJ-3400-PIP-PLA-0245", "Plano Isométrico Línea de Pulpa", "3400", "PIP", "PLA", "C-02", "A", "2025-12-09",
        [
            S2(
                "Plano isométrico de la línea de pulpa de las celdas de flotación, con tramos, "
                "accesorios y ubicación de soportes."
            ),
            S3([
                "PRJ-3400-PIP-ESP-0031 — Especificación de Soportería de Piping",
            ]),
            S4(
                "Notas del isométrico:\n\n"
                "1. Los tramos se numeran de acuerdo al flujo de proceso.\n"
                "2. Los soportes S-1 y S-2 se ubican según la separación entre apoyos de la especificación.\n"
                "3. Material: acero al carbono ASTM A106 Gr.B.\n"
                "4. La línea descarga en el colector de pulpa."
            ),
            S5("Isométrico a escala 1:50 con tabla de tramos."),
            S6("Tabla de materiales del tramo."),
        ],
    )

    # ── 12. MEC-DTS-0118 ── ★ Impacto por entidad + cruce ──
    docs["PRJ-3400-MEC-DTS-0118"] = plantilla(
        "PRJ-3400-MEC-DTS-0118", "Datasheet Celda de Flotación FL-001", "3400", "MEC", "DTS", "C-02", "A", "2025-12-10",
        [
            S2(
                "Datasheet de la celda de flotación FL-001 (celda neumomecánica, 300 m³). "
                "Equipo con anclaje a la fundación F-1 del área 3400."
            ),
            S3([
                "ISO 281 — Rolling bearings — Dynamic load ratings",
            ]),
            S4(
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Peso de la celda (vacía) | 42 | t |",
                "| Peso operativo | 285 | t |",
                "| Carga muerta transmitida a la fundación | 285 | t |",
                "| Potencia del agitador | 45 | kW |",
                "| Potencia instalada total | 55 | kW |",
                "| Motor del agitador | IE3, 45 kW | — |",
                "| Granulometría de alimentación P80 | 210 | µm |",
                "| Granulometría de alimentación f80 | 210 | µm |",
                ""
            ),
            S5(
                "El equipo se ancla a la fundación mediante pernos de anclaje. El fabricante suministra "
                "las cargas dinámicas de operación. La granulometría de alimentación es la indicada en el "
                "criterio de proceso."
            ),
            S6("Pesos, potencia y condiciones de operación del equipo."),
        ],
    )

    # ── 13. AMB-FIL-0003 ── Distractor léxico ──
    docs["PRJ-0000-AMB-FIL-0003"] = plantilla(
        "PRJ-0000-AMB-FIL-0003", "Filosofía de Riesgos y Emergencias", "0000", "AMB", "FIL", "C-01", "A", "2025-12-12",
        [
            S2(
                "Filosofía de gestión de riesgos y respuesta a emergencias del proyecto. "
                "Define roles, procedimientos de evacuación y puntos de encuentro."
            ),
            S3([
                "NCh2369:2003 — Referencia para procedimientos ante eventos naturales",
                "ISO 45001 — Occupational Health and Safety Management",
            ]),
            S4(
                "Los procedimientos consideran la temperatura ambiente de diseño y las condiciones "
                "de operación normal de la planta."
            ),
            S5(
                "Ante un evento sísmico, el personal debe dirigirse a los puntos de encuentro. "
                "Los roles de emergencia activan el protocolo de evacuación en caso de sismo. "
                "Se realizan simulacros de respuesta sísmica dos veces al año. El plan contempla "
                "el corte de energía tras un sismo de magnitud relevante y la revisión de estructuras "
                "luego del evento sísmico."
            ),
            S6("Matriz de riesgos y plan de respuesta."),
        ],
    )

    # ── 14. PRO-ESP-0005 ── Distractor léxico de CHG-02 ──
    docs["PRJ-3400-PRO-ESP-0005"] = plantilla(
        "PRJ-3400-PRO-ESP-0005", "Especificación de Reactivos de Flotación", "3400", "PRO", "ESP", "C-02", "A", "2025-12-14",
        [
            S2(
                "Especificación de los reactivos de flotación de la planta concentradora del área 3400: "
                "colector, espumante y depresor, con sus dosificaciones y control de calidad."
            ),
            S3([]),
            S4(
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Capacidad de tratamiento | 85.000 | tpd |",
                "| Tonelaje de tratamiento nominal | 85.000 | tpd |",
                "| Capacidad de planta instalada | 90.000 | tpd |",
                "| Dosificación de colector | 45 | g/t |",
                "| Granulometría de alimentación P80 | 210 | µm |",
                ""
            ),
            S5(
                "La dosificación de reactivos se ajusta según el tonelaje de tratamiento y la "
                "granulometría de alimentación. La capacidad de tratamiento define el diseño de "
                "los tanques de preparación."
            ),
            S6("Tabla de consumos unitarios por reactivo."),
        ],
    )

    # ── 15. EST-MCA-0080 ── Distractor de área ──
    docs["PRJ-3500-EST-MCA-0080"] = plantilla(
        "PRJ-3500-EST-MCA-0080", "Memoria de Cálculo Estructuras Espesadores", "3500", "EST", "MCA", "C-01", "A", "2025-12-15",
        [
            S2(
                "Memoria de cálculo de las estructuras de soporte de los espesadores del área 3500. "
                "Verificación estructural de puentes de espesador y estanques."
            ),
            S3([
                "NCh433:1996 — Diseño sísmico de edificios",
            ]),
            S4(
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Coeficiente sísmico C | 0,28 | adimensional |",
                "| Razón de amortiguamiento | 0,05 | adimensional |",
                "| Temperatura de diseño ambiental | 10 | °C |",
                "| Temperatura mínima de diseño | -2 | °C |",
                ""
            ),
            S5(
                "Las estructuras de los espesadores se verifican con el coeficiente sísmico del criterio "
                "estructural y las condiciones ambientales del sitio."
            ),
            S6("Factores de utilización de las estructuras de espesadores."),
        ],
    )

    # ── 16. GEO-MCA-0061 ── Raíz de CHG-02 ──
    docs["PRJ-3400-GEO-MCA-0061"] = plantilla(
        "PRJ-3400-GEO-MCA-0061", "Informe Geotécnico Sector Flotación", "3400", "GEO", "MCA", "C-01", "A", "2025-12-18",
        [
            S2(
                "Informe de la campaña geotécnica del sector flotación: sondajes, ensayos de laboratorio "
                "y determinación de los parámetros de suelo de fundación."
            ),
            S3([
                "ASTM D1586 — Standard Penetration Test",
                "ASTM D2487 — Classification of Soils",
            ]),
            S4(
                "Los parámetros de suelo de fundación del sector son:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Capacidad de soporte admisible | 350 | kPa |",
                "| Ángulo de fricción interna φ' | 32 | ° |",
                "| Ángulo de fricción (relleno) | 30 | ° |",
                "| φ' (capa de apoyo) | 32 | ° |",
                ""
            ),
            S5(
                "Se realizaron 12 sondajes y ensayos triaxiales. La capacidad de soporte admisible del "
                "estrato de apoyo se determinó para fundaciones de 3,0 m de ancho a 2,5 m de profundidad. "
                "El ángulo de fricción interna se obtuvo del ensayo triaxial consolidado drenado."
            ),
            S6("Perfil estratigráfico y resultados de laboratorio."),
        ],
    )

    # ── 17. ELE-CRD-0002 ── Raíz eléctrica. Define P-ELE-001/002/003 ──
    docs["PRJ-3400-ELE-CRD-0002"] = plantilla(
        "PRJ-3400-ELE-CRD-0002", "Criterios de Diseño Eléctrico", "3400", "ELE", "CRD", "C-01", "A", "2026-01-12",
        [
            S2(
                "Este criterio define las bases de diseño eléctrico del área de flotación: demanda de "
                "potencia, caídas de tensión admisibles y condiciones de cortocircuito para bandejas, "
                "canalizaciones y tableros. Adopta las cargas estructurales del criterio de referencia "
                "del contrato C-01."
            ),
            S3([
                "PRJ-0000-EST-CRD-0001 — Criterios de Diseño Estructural",
                "IEC 60947-1 — Low-voltage switchgear and controlgear",
                "NCh4/2003 — Instalaciones de consumo en baja tensión",
            ]),
            S4(
                "Los parámetros de diseño eléctrico adoptados para el área son:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Demanda eléctrica máxima | 12.500 | kW |",
                "| Caída de tensión admisible | 5 | % |",
                "| Corriente de cortocircuito de diseño | 25 | kA |",
                ""
            ),
            S5(
                "La demanda máxima esperada del área se verifica contra la capacidad del tablero "
                "principal. La carga eléctrica conectada se reparte en bandejas y canalizaciones "
                "con la caída de tensión de la tabla."
            ),
            S6("Tabla de cargas por tablero y reservas de potencia."),
        ],
    )

    # ── 18. ELE-ESP-0012 ── Mención explícita ──
    docs["PRJ-3400-ELE-ESP-0012"] = plantilla(
        "PRJ-3400-ELE-ESP-0012", "Especificación de Instalaciones Eléctricas", "3400", "ELE", "ESP", "C-01", "A", "2026-01-14",
        [
            S2(
                "Esta especificación fija los requisitos de materiales y montaje de las instalaciones "
                "eléctricas del área de flotación: bandejas, cableado de fuerza y control, tableros y "
                "sistemas de puesta a tierra."
            ),
            S3([
                "PRJ-3400-ELE-CRD-0002 — Criterios de Diseño Eléctrico",
                "IEC 60947-1 — Low-voltage switchgear and controlgear",
                "NCh4/2003 — Instalaciones de consumo en baja tensión",
            ]),
            S4(
                "Las instalaciones se dimensionan con los siguientes parámetros:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Demanda eléctrica máxima | 12.500 | kW |",
                "| Caída de tensión | 5 | % |",
                "| Corriente de cortocircuito de diseño | 25 | kA |",
                ""
            ),
            S5(
                "Los cables de fuerza se seleccionan para soportar la demanda eléctrica máxima de cada "
                "tablero. La caída de tensión admisible se verifica en los tramos más largos."
            ),
            S6("Listado de bandejas, cables y tableros por zona."),
        ],
    )

    # ── 19. ELE-MCA-0043 ── Parámetro en tabla ──
    docs["PRJ-3400-ELE-MCA-0043"] = plantilla(
        "PRJ-3400-ELE-MCA-0043", "Memoria de Cálculo Bandejas Eléctricas", "3400", "ELE", "MCA", "C-01", "A", "2026-01-16",
        [
            S2(
                "Memoria de cálculo de las bandejas portacables del área de flotación: verificación de "
                "la capacidad de llenado, las cargas mecánicas y la demanda de los circuitos que soporta."
            ),
            S3([
                "PRJ-3400-ELE-ESP-0012 — Especificación de Instalaciones Eléctricas",
                "PRJ-3400-ELE-CRD-0002 — Criterios de Diseño Eléctrico",
            ]),
            S4(
                "El cálculo de cada tramo de bandeja se resume en:\n\n"
                "| Tramo | Demanda eléctrica (kW) | Caída de tensión (%) | Corriente de cortocircuito (kA) |",
                "|---|---|---|---|",
                "| B-1 | 4.800 | 2,1 | 25 |",
                "| B-2 | 3.900 | 1,8 | 25 |",
                "| B-3 | 2.600 | 1,4 | 25 |",
                ""
            ),
            S5(
                "La demanda eléctrica de cada tramo se obtiene de los tableros asociados. La caída de "
                "voltaje de cada tramo se compara contra el límite admisible del criterio eléctrico."
            ),
            S6("Factores de ocupación y cargas mecánicas verificadas."),
        ],
    )

    # ── 20. ELE-PLA-0211 ── ★ Herencia sin huella textual ──
    docs["PRJ-3400-ELE-PLA-0211"] = plantilla(
        "PRJ-3400-ELE-PLA-0211", "Plano de Bandejas Eléctricas", "3400", "ELE", "PLA", "C-01", "A", "2026-01-18",
        [
            S2(
                "Plano de planta y elevaciones del sistema de bandejas portacables del área de flotación, "
                "con tramos, soportes y recorridos de los circuitos de fuerza y control."
            ),
            S3([
                "PRJ-3400-ELE-MCA-0043 — Memoria de Cálculo Bandejas Eléctricas",
            ]),
            S4(
                "Notas generales del plano:\n\n"
                "1. Los tramos B-1 a B-3 siguen los recorridos de la memoria de cálculo indicada.\n"
                "2. Los soportes se fijan a las estructuras del área.\n"
                "3. Separación mínima entre bandejas de fuerza y control: 300 mm.\n"
                "4. Ver láminas ELE-0211-A y ELE-0211-B.\n\n"
                "Las dimensiones y niveles corresponden a la memoria de cálculo de referencia."
            ),
            S5("Recorridos de bandejas con sus soportes tipo E-1 y E-2."),
            S6("Listado de tramos, longitudes y soportes."),
        ],
    )

    # ── 21. ELE-MCA-0081 ── Distractor de área (3500) ──
    docs["PRJ-3500-ELE-MCA-0081"] = plantilla(
        "PRJ-3500-ELE-MCA-0081", "Memoria de Cálculo Eléctrica Espesadores", "3500", "ELE", "MCA", "C-01", "A", "2026-01-20",
        [
            S2(
                "Memoria de cálculo de la alimentación eléctrica de los espesadores del área 3500: "
                "demanda de los motores de accionamiento y verificación de los tableros locales."
            ),
            S3([
                "IEC 60947-1 — Low-voltage switchgear and controlgear",
            ]),
            S4(
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Demanda eléctrica máxima | 2.800 | kW |",
                "| Caída de tensión | 4 | % |",
                "| Corriente de cortocircuito de diseño | 16 | kA |",
                ""
            ),
            S5(
                "La demanda eléctrica máxima de los espesadores se alimenta desde el tablero general "
                "del área 3500, independiente del sistema de flotación."
            ),
            S6("Cargas por espesador y reservas del tablero local."),
        ],
    )

    # ── 22. HID-CRD-0003 ── Raíz hidráulica. Define P-HID-001/002/003 ──
    docs["PRJ-3400-HID-CRD-0003"] = plantilla(
        "PRJ-3400-HID-CRD-0003", "Criterios de Diseño Hidráulico", "3400", "HID", "CRD", "C-01", "A", "2026-01-22",
        [
            S2(
                "Este criterio define las bases de diseño de los sistemas de agua y bombeo del área de "
                "flotación: caudales de servicio, alturas de elevación y presiones de diseño de las "
                "líneas. Adopta las cargas estructurales del criterio de referencia del contrato C-01."
            ),
            S3([
                "PRJ-0000-EST-CRD-0001 — Criterios de Diseño Estructural",
                "ANSI/HI 9.6 — Rotodynamic pumps for pump intake design",
                "ASME B31.3 — Process Piping",
            ]),
            S4(
                "Los parámetros de diseño hidráulico adoptados son:\n\n"
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Caudal de bombeo | 320 | L/s |",
                "| Altura de elevación | 32 | m |",
                "| Presión de diseño de la línea | 12 | bar |",
                ""
            ),
            S5(
                "El caudal de la bomba de pulpa se dimensiona para el caudal de diseño nominal del "
                "servicio. La altura manométrica total se verifica contra la altura de carga requerida "
                "por el proceso y la presión de operación de las líneas."
            ),
            S6("Matriz de caudales y presiones por servicio."),
        ],
    )

    # ── 23. HID-ESP-0013 ── Mención explícita ──
    docs["PRJ-3400-HID-ESP-0013"] = plantilla(
        "PRJ-3400-HID-ESP-0013", "Especificación de Agua y Bombeo", "3400", "HID", "ESP", "C-01", "A", "2026-01-24",
        [
            S2(
                "Esta especificación establece los requisitos de los equipos de bombeo y de las líneas "
                "de agua y pulpa del área de flotación: materiales, caudales y presiones de servicio."
            ),
            S3([
                "PRJ-3400-HID-CRD-0003 — Criterios de Diseño Hidráulico",
                "ASME B31.3 — Process Piping",
            ]),
            S4(
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Caudal de bombeo | 320 | L/s |",
                "| Altura de elevación | 32 | m |",
                "| Presión de diseño de la línea | 12 | bar |",
                ""
            ),
            S5(
                "Las bombas se seleccionan para entregar el caudal de bombeo a la altura de elevación "
                "indicada, con la presión de operación máxima de la línea."
            ),
            S6("Listado de bombas y líneas por servicio."),
        ],
    )

    # ── 24. HID-MCA-0044 ── Parámetro en tabla ──
    docs["PRJ-3400-HID-MCA-0044"] = plantilla(
        "PRJ-3400-HID-MCA-0044", "Memoria de Cálculo Red de Agua", "3400", "HID", "MCA", "C-01", "A", "2026-01-26",
        [
            S2(
                "Memoria de cálculo de la red de agua de servicio y de la línea de pulpa del área de "
                "flotación: verificación hidráulica de tramos, bombas y presiones."
            ),
            S3([
                "PRJ-3400-HID-ESP-0013 — Especificación de Agua y Bombeo",
                "PRJ-3400-HID-CRD-0003 — Criterios de Diseño Hidráulico",
            ]),
            S4(
                "El balance hidráulico se resume en:\n\n"
                "| Tramo | Caudal de bombeo (L/s) | Presión de diseño (bar) | Velocidad (m/s) |",
                "|---|---|---|---|",
                "| AG-01 | 320 | 12 | 2,3 |",
                "| AG-02 | 280 | 11 | 2,0 |",
                "| PU-01 | 320 | 12 | 2,5 |",
                ""
            ),
            S5(
                "El caudal de diseño de cada tramo se obtiene del criterio hidráulico. La presión de "
                "diseño de la línea se compara contra el espesor de pared seleccionado."
            ),
            S6("Pérdidas de carga y golpe de ariete verificados."),
        ],
    )

    # ── 25. HID-PLA-0212 ── ★ Herencia sin huella textual ──
    docs["PRJ-3400-HID-PLA-0212"] = plantilla(
        "PRJ-3400-HID-PLA-0212", "Plano de Redes de Agua", "3400", "HID", "PLA", "C-01", "A", "2026-01-28",
        [
            S2(
                "Plano de planta de la red de agua de servicio y de la línea de pulpa del área de "
                "flotación, con tramos, válvulas y accesorios."
            ),
            S3([
                "PRJ-3400-HID-MCA-0044 — Memoria de Cálculo Red de Agua",
            ]),
            S4(
                "Notas generales del plano:\n\n"
                "1. Los tramos AG-01, AG-02 y PU-01 siguen el balance de la memoria de cálculo indicada.\n"
                "2. Las válvulas de aislamiento se ubican en los puntos de servicio.\n"
                "3. Material: acero al carbono ASTM A106 Gr.B.\n"
                "4. La línea de pulpa descarga en el colector de las celdas de flotación.\n\n"
                "Las dimensiones y niveles corresponden a la memoria de cálculo de referencia."
            ),
            S5("Isométricos de los tramos principales con accesorios."),
            S6("Tabla de materiales y cantidades por tramo."),
        ],
    )

    # ── 26. MEC-DTS-0119 ── ★ Cruce de contrato: bomba usa P-HID-001/002 ──
    docs["PRJ-3400-MEC-DTS-0119"] = plantilla(
        "PRJ-3400-MEC-DTS-0119", "Datasheet Bomba de Pulpa P-101", "3400", "MEC", "DTS", "C-02", "A", "2026-02-02",
        [
            S2(
                "Datasheet de la bomba de pulpa P-101 (bomba centrífuga para descarga de las celdas de "
                "flotación). Equipo con anclaje a la fundación del sector, provisto por el contrato C-02."
            ),
            S3([
                "ISO 5199 — Technical specifications for centrifugal pumps — Class II",
            ]),
            S4(
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Caudal de bombeo | 320 | L/s |",
                "| Altura manométrica | 32 | m |",
                "| Altura de carga de succión | 3,0 | m |",
                "| Presión de diseño | 12 | bar |",
                "| Presión de operación normal | 10 | bar |",
                "| Peso del equipo en operación | 6,5 | t |",
                ""
            ),
            S5(
                "El equipo se ancla a la fundación mediante pernos de anclaje. El fabricante suministra "
                "la curva de la bomba para la altura de elevación indicada y el caudal de diseño del "
                "servicio."
            ),
            S6("Curvas de operación y condiciones de diseño del equipo."),
        ],
    )

    # ── 27. EST-ESP-0008 ── Mención explícita de P-MAT-002/003 ──
    docs["PRJ-3400-EST-ESP-0008"] = plantilla(
        "PRJ-3400-EST-ESP-0008", "Especificación de Fundaciones de Bandejas Eléctricas", "3400", "EST", "ESP", "C-01", "A", "2026-02-04",
        [
            S2(
                "Esta especificación fija los requisitos de hormigón, armaduras y recubrimientos de las "
                "fundaciones de las bandejas eléctricas del área de flotación, soportadas sobre las "
                "estructuras de la nave."
            ),
            S3([
                "PRJ-0000-EST-CRD-0001 — Criterios de Diseño Estructural",
                "ACI 318-19 — Building Code Requirements for Structural Concrete",
            ]),
            S4(
                "| Parámetro | Valor | Unidad |",
                "|---|---|---|",
                "| Resistencia del hormigón f'c | 30 | MPa |",
                "| Recubrimiento del hormigón | 75 | mm |",
                "| Recubrimiento de las armaduras | 50 | mm |",
                "| Recubrimiento nominal en ambiente industrial | 75 | mm |",
                ""
            ),
            S5(
                "Las fundaciones de bandejas se ejecutan con la resistencia característica a compresión "
                "de la tabla. El recubrimiento del hormigón cumple el mínimo exigido para ambiente "
                "industrial."
            ),
            S6("Tabla de volúmenes de hormigón por tipo de fundación."),
        ],
    )

    # ── 28. EST-MCA-0045 ── Nodo de convergencia ELE→EST ──
    docs["PRJ-3400-EST-MCA-0045"] = plantilla(
        "PRJ-3400-EST-MCA-0045", "Memoria de Cálculo Fundaciones de Bandejas", "3400", "EST", "MCA", "C-01", "A", "2026-02-06",
        [
            S2(
                "Memoria de cálculo de las fundaciones de los soportes de las bandejas eléctricas del "
                "área de flotación. Se verifican las presiones de contacto bajo las cargas de las "
                "bandejas y su contenido."
            ),
            S3([
                "PRJ-3400-EST-ESP-0008 — Especificación de Fundaciones de Bandejas Eléctricas",
                "PRJ-3400-ELE-PLA-0211 — Plano de Bandejas Eléctricas",
            ]),
            S4(
                "| Fundación | Carga axial (kN) | Presión actuante (kPa) | Verificación |",
                "|---|---|---|---|",
                "| F-E1 | 180 | 92 | OK |",
                "| F-E2 | 205 | 98 | OK |",
                "| F-E3 | 150 | 86 | OK |",
                ""
            ),
            S5(
                "Las cargas se adoptan del plano de bandejas eléctricas de referencia y de la "
                "especificación de fundaciones. El hormigón y su recubrimiento del hormigón cumplen la "
                "especificación indicada."
            ),
            S6("Tabla de dimensiones de fundaciones y volumen de hormigón."),
        ],
    )

    # ── 29. EST-PLA-0213 ── ★ Herencia sin huella textual ──
    docs["PRJ-3400-EST-PLA-0213"] = plantilla(
        "PRJ-3400-EST-PLA-0213", "Plano de Fundaciones de Bandejas Eléctricas", "3400", "EST", "PLA", "C-01", "A", "2026-02-08",
        [
            S2(
                "Plano de planta de las fundaciones de los soportes de bandejas eléctricas, con ejes, "
                "niveles y detalles de armadura."
            ),
            S3([
                "PRJ-3400-EST-MCA-0045 — Memoria de Cálculo Fundaciones de Bandejas",
            ]),
            S4(
                "Notas generales del plano:\n\n"
                "1. Hormigón f'c = 30 MPa.\n"
                "2. Acero de refuerzo G60.\n"
                "3. Los ejes coinciden con el recorrido de las bandejas del área.\n"
                "4. Ver detalles DE-1 y DE-2.\n\n"
                "Las dimensiones de cada fundación corresponden a la memoria de cálculo indicada."
            ),
            S5("Detalles de armadura de las fundaciones F-E1 a F-E3."),
            S6("Cuadro de cantidades de hormigón y acero por fundación."),
        ],
    )

    # ── 30. EST-MTO-0302 ── ★ Hoja del árbol, solo cantidades ──
    docs["PRJ-3400-EST-MTO-0302"] = plantilla(
        "PRJ-3400-EST-MTO-0302", "Cubicación de Hormigón de Fundaciones", "3400", "EST", "MTO", "C-01", "A", "2026-02-10",
        [
            S2(
                "Cubicación de hormigón y acero de las fundaciones de bandejas eléctricas del área de "
                "flotación. Contiene únicamente cantidades por partida."
            ),
            S3([
                "PRJ-3400-EST-PLA-0213 — Plano de Fundaciones de Bandejas Eléctricas",
            ]),
            S4(
                "La cubicación se elabora a partir del plano de fundaciones de referencia."
            ),
            S5(
                "Se listan los volúmenes de hormigón y las masas de acero por fundación."
            ),
            S6(
                "| Partida | Fundación | Volumen (m³) | Acero (t) |",
                "|---|---|---|---|",
                "| 1 | F-E1 | 12,0 | 1,1 |",
                "| 2 | F-E2 | 14,5 | 1,3 |",
                "| 3 | F-E3 | 10,0 | 0,9 |",
                ""
            ),
        ],
    )

    # ── Escribir archivos ──
    for num, titulo, area, esp, tipo, contrato, rev in DOCS:
        with open(os.path.join(DOCS_DIR, num + "_Rev" + rev + ".md"), "w", encoding="utf-8") as f:
            f.write(docs[num])

    # ── registro.csv ──
    with open(os.path.join(CORPUS_DIR, "registro.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["doc_id", "doc_number", "doc_title", "area", "especialidad", "tipo", "revision",
                    "contrato", "originador", "fecha_registro", "estado", "archivo"])
        for i, (num, titulo, area, esp, tipo, contrato, rev) in enumerate(DOCS, start=1):
            w.writerow([i, num, titulo, area, esp, tipo, rev, contrato,
                        "Experto " + contrato, "2026-01-10", "APROBADO", num + "_Rev" + rev + ".md"])

    # ── ground_truth.csv ── (desde corpus/manifiesto.yaml)
    with open(os.path.join(CORPUS_DIR, "manifiesto.yaml"), encoding="utf-8") as f:
        manifiesto = yaml.safe_load(f)
    roles = manifiesto["roles"]
    cambios = manifiesto["cambios"]
    numeros = [num for num, *_ in DOCS]
    with open(os.path.join(CORPUS_DIR, "ground_truth.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["change_id", "doc_number", "estado_esperado", "rol", "ruta_esperada", "razon"])
        for cambio in sorted(cambios):
            estados = cambios[cambio].get("estados", {})
            rutas = cambios[cambio].get("rutas", {})
            razones = cambios[cambio].get("razones", {})
            roles_activos = cambios[cambio].get("roles", roles)
            for num in numeros:
                w.writerow([cambio, num, estados.get(num, "FUERA"), roles_activos.get(num, ""),
                            rutas.get(num, ""), razones.get(num, "")])

    # ── cambios YAML ──
    cambios = {
        "CHG-DEMO-01.yaml": """change_id: CHG-DEMO-01
titulo: "Actualización de norma de diseño sísmico industrial"
gatillo: normativo
fecha_deteccion: 2026-02-10
declarado_por: "Experto contrato C-01"

delta:
  normas:
    - codigo: "NCh2369"
      version_anterior: "2003"
      version_nueva: "2023"
  parametros:
    - codigo: P-SIS-003
      nombre_local: "coeficiente sísmico C"
      direccion: aumenta
      magnitud_relativa: "+20%"
    - codigo: P-SIS-005
      nombre_local: "razón de amortiguamiento"
      direccion: disminuye
  entidades:
    areas: ["3400"]

alcance_declarado:
  areas: ["3400"]
  contratos: ["C-01"]
  confianza_alcance: parcial

magnitud_cualitativa: alta
""",
        "CHG-DEMO-02.yaml": """change_id: CHG-DEMO-02
titulo: "Resultados de campaña geotécnica complementaria — sector flotación"
gatillo: informacion_nueva
fecha_deteccion: 2026-03-05
declarado_por: "Experto contrato C-01"

delta:
  parametros:
    - codigo: P-GEO-001
      nombre_local: "capacidad de soporte admisible"
      valor_anterior: "350 kPa"
      valor_nuevo: "220 kPa"
      direccion: disminuye
      magnitud_relativa: "-37%"
  normas: []
  entidades:
    areas: ["3400"]

alcance_declarado:
  areas: ["3400"]
  contratos: ["C-01"]
  confianza_alcance: completo

magnitud_cualitativa: media
""",
        "CHG-DEMO-03.yaml": """change_id: CHG-DEMO-03
titulo: "Reducción del 30% de la capacidad de tratamiento de la planta"
gatillo: cambio_de_alcance
fecha_deteccion: 2026-08-10
declarado_por: "Experto contrato C-01"

delta:
  parametros:
    - codigo: P-CAP-001
      nombre_local: "capacidad de tratamiento"
      valor_anterior: "85.000 tpd"
      valor_nuevo: "59.500 tpd"
      direccion: disminuye
      magnitud_relativa: "-30%"
    - codigo: P-MEC-002
      nombre_local: "potencia del agitador"
      valor_anterior: "45 kW"
      valor_nuevo: "31.5 kW"
      direccion: disminuye
      magnitud_relativa: "-30%"
  normas: []
  entidades:
    areas: ["3400"]

alcance_declarado:
  areas: ["3400"]
  contratos: ["C-01"]
  confianza_alcance: completo

magnitud_cualitativa: media
""",
        "CHG-DEMO-04.yaml": """change_id: CHG-DEMO-04
titulo: "Incremento de la demanda eléctrica del área de flotación"
gatillo: cambio_de_alcance
fecha_deteccion: 2026-08-12
declarado_por: "Experto contrato C-01"

delta:
  parametros:
    - codigo: P-ELE-001
      nombre_local: "demanda eléctrica máxima"
      valor_anterior: "10.200 kW"
      valor_nuevo: "12.500 kW"
      direccion: aumenta
      magnitud_relativa: "+23%"
  normas: []
  entidades:
    areas: ["3400"]

alcance_declarado:
  areas: ["3400"]
  contratos: ["C-01"]
  confianza_alcance: parcial

magnitud_cualitativa: media
""",
        "CHG-DEMO-05.yaml": """change_id: CHG-DEMO-05
titulo: "Ampliación del sistema de bombeo de pulpa de flotación"
gatillo: cambio_de_alcance
fecha_deteccion: 2026-08-14
declarado_por: "Experto contrato C-01"

delta:
  parametros:
    - codigo: P-HID-001
      nombre_local: "caudal de bombeo"
      valor_anterior: "260 L/s"
      valor_nuevo: "320 L/s"
      direccion: aumenta
      magnitud_relativa: "+23%"
    - codigo: P-HID-002
      nombre_local: "altura de elevación"
      valor_anterior: "26 m"
      valor_nuevo: "32 m"
      direccion: aumenta
      magnitud_relativa: "+23%"
  normas: []
  entidades:
    areas: ["3400"]

alcance_declarado:
  areas: ["3400"]
  contratos: ["C-01"]
  confianza_alcance: completo

magnitud_cualitativa: media
""",
    }
    for nombre, contenido in cambios.items():
        with open(os.path.join(CAMBIOS_DIR, nombre), "w", encoding="utf-8") as f:
            f.write(contenido)

    print("Corpus generado: %d documentos" % len(docs))


if __name__ == "__main__":
    build_all()
