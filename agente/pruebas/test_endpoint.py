"""POST /api/agente con el agente de guion: respuesta, 422 y 503."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.routers.agente import router

from .conftest import ruta


@pytest.fixture
def cliente():
    app = FastAPI()
    app.include_router(router)
    with TestClient(app) as c:
        c.app_ = app
        yield c


def test_responde_con_la_ruta_y_los_pasos(cliente, armar):
    cliente.app_.state.agente, _, _ = armar([ruta("fuera_de_alcance")])
    r = cliente.post("/api/agente", json={"mensaje": "canciones con mucho bajo"})

    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["ruta"] == "fuera_de_alcance" and cuerpo["pasos"] and cuerpo["turno"]


def test_mensaje_vacio_es_422(cliente, armar):
    cliente.app_.state.agente, _, _ = armar([])
    r = cliente.post("/api/agente", json={"mensaje": "  "})
    assert r.status_code == 422 and "Escribe" in r.json()["detail"]


def test_sin_clave_es_503(cliente):
    cliente.app_.state.agente = None
    r = cliente.post("/api/agente", json={"mensaje": "playlist de desamor"})
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]
