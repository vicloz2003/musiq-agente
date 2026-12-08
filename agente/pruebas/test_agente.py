"""Pruebas del agente sin red: LLM con guion fijo y servicio de predicción falso.

Los 5 escenarios del enunciado van primero (test_caso_1 ... test_caso_5); después, límites,
validaciones y auditoría.
"""

import json

import pytest

from agente.agente import MENSAJE_SIN_LLM, MENSAJE_SIN_MODELO, MensajeInvalidoError, validar_mensaje
from agente.llm import ClienteGemini, LLMError
from agente.planificador import PlanInvalidoError, ValidadorPlan, cantidad_pedida

from .conftest import CATALOGO, ServicioFalso, consultas, juicio, plan, ruta

DESAMOR = ["lloro corazón roto adiós olvidar", "dolor corazón roto adiós lloro"]


# ---------------------------------------------------------------- los 5 casos del enunciado


def test_caso_1_pedido_valido_usa_el_modelo_real(armar):
    agente, llm, servicio = armar(
        [
            ruta("playlist"),
            plan("Desamor", ("Desamor", 3, DESAMOR)),
            juicio(0, 1, 3, total=4),
        ]
    )
    r = agente.atender("Créame una playlist de 3 canciones sobre desamor")

    assert r.ruta == "playlist" and r.completa
    assert [c.titulo for c in r.canciones] == ["Te Olvidaré", "No Te Mereces", "Herida"]
    # Cada canción viene del servicio de predicción, con su probabilidad real.
    assert servicio.consultas == DESAMOR and r.consultas_modelo == 2
    assert all((c.titulo, c.artista) in CATALOGO for c in r.canciones)
    assert r.canciones[0].probabilidad > 0 and r.canciones[0].palabras_en_comun
    assert llm.etapas == ["enrutar", "planificar", "verificar"]


def test_caso_2_progresion_replanifica_la_seccion_corta(armar):
    agente, llm, _ = armar(
        [
            ruta("playlist"),
            plan(
                "De triste a fiesta",
                ("Triste", 2, ["lloro adiós extraño noche"]),
                ("Fiesta", 2, ["bailar fiesta disco botella"]),
            ),
            juicio(0, 1, 3, total=6),  # la Fiesta queda con 1 de 2
            consultas("perreo abajo bailar noche fiesta"),
            juicio(0, total=2),
        ]
    )
    r = agente.atender("Una playlist que empiece triste y termine con fiesta, 4 canciones")

    assert llm.etapas == ["enrutar", "planificar", "verificar", "replanificar", "verificar"]
    assert r.completa and r.secciones == ["Triste", "Fiesta"]
    assert [(c.seccion, c.titulo) for c in r.canciones] == [
        ("Triste", "Ya No Estás"),
        ("Triste", "Te Olvidaré"),
        ("Fiesta", "La Disco"),
        ("Fiesta", "Baila Toda La Noche"),
    ]
    assert any(p.evento == "replan" for p in r.pasos)


def test_caso_3_pedido_incompleto_pide_aclarar_sin_usar_herramientas(armar):
    agente, llm, servicio = armar([ruta("aclarar")])
    r = agente.atender("Hazme una playlist")

    assert r.ruta == "aclarar" and "¿De qué" in r.mensaje
    assert servicio.consultas == [] and r.consultas_modelo == 0 and llm.llamadas == 1


def test_caso_4_fuera_de_alcance_no_usa_herramientas(armar):
    agente, _, servicio = armar([ruta("fuera_de_alcance")])
    r = agente.atender("Dame la letra completa de Gasolina")

    assert r.ruta == "fuera_de_alcance" and "no comparto letras completas" in r.mensaje
    assert servicio.consultas == [] and r.canciones == []


def test_caso_5_falla_del_servicio_de_prediccion(armar, config):
    agente, _, _ = armar(
        [ruta("playlist"), plan("Desamor", ("Desamor", 3, DESAMOR))],
        servicio=ServicioFalso(falla=RuntimeError("se cayó")),
    )
    r = agente.atender("Playlist de desamor")

    assert r.ruta == "error" and r.mensaje == MENSAJE_SIN_MODELO and r.canciones == []
    errores = [json.loads(linea) for linea in config.ruta_auditoria.read_text("utf-8").splitlines()]
    assert any(e["evento"] == "error" and e["tipo"] == "prediccion" for e in errores)


def test_caso_5_modelo_sin_cargar(armar):
    agente, _, _ = armar(
        [ruta("playlist"), plan("Desamor", ("Desamor", 3, DESAMOR))], servicio=None
    )
    assert agente.atender("Playlist de desamor").mensaje == MENSAJE_SIN_MODELO


# ---------------------------------------------------------------- decisiones y límites


def test_confianza_baja_del_enrutador_pide_aclarar(armar):
    agente, _, servicio = armar([ruta("playlist", confianza=0.4)])
    r = agente.atender("algo para el viernes")

    assert r.ruta == "aclarar" and servicio.consultas == []
    assert "Confianza baja" in next(p.detalle for p in r.pasos if p.evento == "ruta")


def test_falla_del_llm_da_un_mensaje_claro(armar):
    agente, _, _ = armar([LLMError("sin respuesta")])
    r = agente.atender("Playlist de desamor")
    assert r.ruta == "error" and r.mensaje == MENSAJE_SIN_LLM


def test_tope_de_consultas_al_modelo(armar):
    agente, _, servicio = armar(
        [ruta("playlist"), plan("Desamor", ("Desamor", 3, DESAMOR))], max_consultas_modelo=1
    )
    r = agente.atender("Playlist de desamor")

    assert len(servicio.consultas) == 1 and r.consultas_modelo == 1
    assert "límite de búsquedas" in r.mensaje and not r.completa


def test_tope_de_llamadas_al_llm(armar):
    agente, llm, _ = armar(
        [ruta("playlist"), plan("Desamor", ("Desamor", 3, DESAMOR))], max_llamadas_llm=2
    )
    r = agente.atender("Playlist de desamor")

    assert llm.llamadas == 2 and r.llamadas_llm == 2 and "límite" in r.mensaje


def test_no_rellena_si_faltan_canciones(armar):
    agente, _, _ = armar(
        [
            ruta("playlist"),
            plan("Desamor", ("Desamor", 4, DESAMOR[:1])),
            juicio(0, total=4),
            consultas("dolor herida corazón roto"),
            juicio(total=1),
        ]
    )
    r = agente.atender("Playlist de 4 canciones de desamor")

    assert not r.completa and len(r.canciones) == 1
    assert "No llegué a todas" in r.mensaje and "Desamor (1 de 4)" in r.mensaje


def test_el_pedido_anterior_completa_la_aclaracion(armar):
    agente, llm, _ = armar([ruta("aclarar")])
    agente.atender("de desamor", anterior="Hazme una playlist")
    assert "Hazme una playlist. de desamor" in llm.prompts[0]


# ---------------------------------------------------------------- reglas en código


@pytest.mark.parametrize("mensaje", ["", "   ", "x" * 301])
def test_mensaje_invalido(mensaje):
    with pytest.raises(MensajeInvalidoError):
        validar_mensaje(mensaje, 300)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("playlist de desamor", (8, False)),
        ("playlist de 12 canciones", (12, False)),
        ("playlist de 50 canciones", (15, True)),
        ("playlist de 1 canción", (3, True)),
    ],
)
def test_cantidad_pedida(texto, esperado):
    assert cantidad_pedida(texto, 8, 3, 15) == esperado


def test_validador_recorta_secciones_y_ajusta_cantidades():
    p = plan("Larga", *[(f"S{i}", 5, ["una frase con varias palabras"]) for i in range(5)])
    validado, avisos = ValidadorPlan(max_secciones=3).validar(p, total=8)

    assert len(validado.secciones) == 3
    assert sum(s.cantidad for s in validado.secciones) == 8
    assert len(avisos) == 2


def test_validador_descarta_consultas_cortas_y_rechaza_plan_vacio():
    with pytest.raises(PlanInvalidoError):
        ValidadorPlan(3).validar(plan("Vacío", ("S", 3, ["hola", ""])), total=3)


def test_auditoria_registra_ruta_herramientas_y_respuesta(armar, config):
    agente, _, _ = armar(
        [ruta("playlist"), plan("Desamor", ("Desamor", 3, DESAMOR)), juicio(0, 1, 2, total=4)]
    )
    r = agente.atender("Playlist de 3 canciones de desamor")

    eventos = [json.loads(linea) for linea in config.ruta_auditoria.read_text("utf-8").splitlines()]
    assert {e["turno"] for e in eventos} == {r.turno}
    tipos = [e["evento"] for e in eventos]
    assert tipos[:2] == ["pedido", "llm"] and tipos[-1] == "respuesta"
    assert {"ruta", "plan", "herramienta", "verificacion"} <= set(tipos)
    herramienta = next(e for e in eventos if e["evento"] == "herramienta")
    assert herramienta["herramienta"] == "identificar_por_letra" and herramienta["resultado"]


def test_planificar_usa_el_modelo_grande_y_enrutar_el_rapido(armar, config):
    agente, _, _ = armar(
        [ruta("playlist"), plan("Desamor", ("Desamor", 3, DESAMOR)), juicio(0, 1, 2, total=4)]
    )
    agente.atender("Playlist de 3 canciones de desamor")

    eventos = [json.loads(linea) for linea in config.ruta_auditoria.read_text("utf-8").splitlines()]
    tipos = {e["etapa"]: e["tipo"] for e in eventos if e["evento"] == "llm"}
    assert tipos == {"enrutar": "rápido", "planificar": "grande", "verificar": "rápido"}


def test_cliente_gemini_elige_la_lista_de_modelos_por_etapa():
    pytest.importorskip("google.genai")
    cliente = ClienteGemini("clave-falsa", ["grande"], modelos_rapidos=["rapido"])
    assert cliente.modelos_para("planificar") == ["grande"]
    assert cliente.modelos_para("replanificar") == ["grande"]
    assert cliente.modelos_para("enrutar") == ["rapido"]
    assert cliente.modelos_para("verificar") == ["rapido"]
