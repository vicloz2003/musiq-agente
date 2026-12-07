"""La herramienta con el modelo real de Musiq (se salta si models/model.joblib no está)."""

import pytest

from agente.config import RAIZ
from agente.herramientas import HerramientaIdentificar, ServicioError

MODELO = RAIZ / "models" / "model.joblib"


@pytest.fixture(scope="module")
def herramienta():
    if not MODELO.exists():
        pytest.skip("Falta models/model.joblib (python -m src.pipeline)")
    from backend.app.prediccion import Predictor

    return HerramientaIdentificar(Predictor.cargar(MODELO, 0.3, 0.4))


def test_devuelve_las_cinco_candidatas_del_modelo(herramienta):
    candidatas = herramienta.ejecutar("vamos a bailar toda la noche en la fiesta")

    assert len(candidatas) == 5
    assert all(0 <= c.probabilidad <= 1 for c in candidatas)
    assert any("bailar" in c.palabras_en_comun for c in candidatas)


def test_las_palabras_vacias_no_cuentan_como_evidencia(herramienta):
    candidatas = herramienta.ejecutar("tus mis nada después aunque mucho del nos")
    assert all(c.palabras_en_comun == [] for c in candidatas)


def test_sin_modelo_avisa_con_un_error_claro():
    with pytest.raises(ServicioError, match="no está cargado"):
        HerramientaIdentificar(None).ejecutar("una frase cualquiera de prueba")
