"""Dobles de prueba: un servicio de predicción falso y su índice de palabras.

El servicio falso imita al Predictor de Musiq: ordena las canciones por cuántas palabras de la
consulta aparecen en su «letra» (un conjunto de palabras inventadas) y devuelve 5 candidatas.
"""

import pytest

from agente.agente import AgenteMusiq
from agente.config import ConfigAgente
from agente.esquemas import Juicio, NuevasConsultas, Plan, Ruta, Seccion, Veredicto
from agente.llm import ClienteGuion

CATALOGO = {
    ("Te Olvidaré", "Artista A"): {"olvidar", "lloro", "corazón", "roto", "adiós"},
    ("No Te Mereces", "Artista B"): {"lloro", "corazón", "engañaste", "adiós"},
    ("Ya No Estás", "Artista C"): {"adiós", "lloro", "extraño", "noche"},
    ("Herida", "Artista D"): {"corazón", "roto", "dolor"},
    ("Baila Toda La Noche", "Artista E"): {"bailar", "fiesta", "noche", "perreo"},
    ("La Disco", "Artista F"): {"fiesta", "disco", "bailar", "botella"},
    ("Hasta Abajo", "Artista G"): {"perreo", "abajo", "disco", "bailar"},
    ("Genérica", "Artista H"): {"noche", "siempre", "quiero"},
}


class ServicioFalso:
    def __init__(self, falla: Exception | None = None):
        self.falla = falla
        self.consultas: list[str] = []

    def predecir(self, texto: str) -> dict:
        self.consultas.append(texto)
        if self.falla:
            raise self.falla
        palabras = set(texto.lower().split())
        puntajes = sorted(CATALOGO.items(), key=lambda kv: -len(kv[1] & palabras))[:5]
        total = sum(len(letra & palabras) for _, letra in puntajes) or 1
        candidatas = [
            {"titulo": t, "artista": a, "probabilidad": len(letra & palabras) / total}
            for (t, a), letra in puntajes
        ]
        return {"candidatas": candidatas}


class IndiceFalso:
    def palabras_en_comun(self, consulta: str, titulo: str, artista: str) -> list[str]:
        letra = CATALOGO.get((titulo, artista), set())
        return [p for p in dict.fromkeys(consulta.lower().split()) if p in letra]


# ---------- atajos para escribir guiones ----------


def ruta(nombre: str, confianza: float = 0.95) -> Ruta:
    return Ruta(ruta=nombre, confianza=confianza, motivo="prueba")


def plan(titulo: str, *secciones: tuple[str, int, list[str]]) -> Plan:
    return Plan(
        titulo=titulo,
        secciones=[Seccion(nombre=n, cantidad=c, consultas=q) for n, c, q in secciones],
    )


def juicio(*aceptadas: int, total: int) -> Juicio:
    return Juicio(veredictos=[Veredicto(id=i, encaja=i in aceptadas) for i in range(total)])


def consultas(*frases: str) -> NuevasConsultas:
    return NuevasConsultas(consultas=list(frases))


@pytest.fixture
def config(tmp_path):
    return ConfigAgente(gemini_api_key=None, ruta_auditoria=tmp_path / "auditoria.jsonl")


@pytest.fixture
def armar(config):
    """armar(guion, servicio=None, **cambios_de_config) -> (agente, llm, servicio)."""

    def _armar(guion, servicio="falso", **cambios):
        if servicio == "falso":
            servicio = ServicioFalso()
        cfg = ConfigAgente(**{**config.__dict__, **cambios})
        llm = ClienteGuion(guion)
        return AgenteMusiq(llm, servicio, cfg, indice=IndiceFalso()), llm, servicio

    return _armar
