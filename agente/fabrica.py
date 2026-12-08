"""Arma el agente con la configuración del entorno. La usan la API y los scripts."""

from agente.agente import AgenteMusiq
from agente.config import ConfigAgente
from agente.llm import ClienteGemini


class AgenteNoConfiguradoError(RuntimeError):
    """Falta GEMINI_API_KEY en el .env."""


def crear_agente(servicio, config: ConfigAgente | None = None) -> AgenteMusiq:
    config = config or ConfigAgente.desde_entorno()
    if not config.gemini_api_key:
        raise AgenteNoConfiguradoError("Falta GEMINI_API_KEY en el archivo .env")
    llm = ClienteGemini(
        config.gemini_api_key,
        config.modelos,
        config.timeout_s,
        config.reintentos_por_modelo,
        modelos_rapidos=config.modelos_rapidos,
    )
    return AgenteMusiq(llm, servicio, config)
