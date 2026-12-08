"""Configuración del agente: variables de entorno con valores por defecto.

Las reglas (topes, umbrales, límites) viven aquí y en el código, no en los prompts.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent

# Modelo grande (planificar y replanificar) y modelo rápido (enrutar y verificar). Cada lista
# empieza por el preferido; los demás son respaldo si la capa gratis no responde.
MODELOS_POR_DEFECTO = "gemini-3.5-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite"
MODELOS_RAPIDOS_POR_DEFECTO = "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.5-flash"


def _lista(valor: str) -> list[str]:
    return [parte.strip() for parte in valor.split(",") if parte.strip()]


@dataclass(frozen=True)
class ConfigAgente:
    gemini_api_key: str | None = None
    modelos: list[str] = field(default_factory=lambda: _lista(MODELOS_POR_DEFECTO))
    modelos_rapidos: list[str] = field(default_factory=lambda: _lista(MODELOS_RAPIDOS_POR_DEFECTO))
    timeout_s: float = 25.0
    reintentos_por_modelo: int = 2

    # Topes del agente
    max_llamadas_llm: int = 8  # por pedido: enrutar, planificar, verificar y replanificar
    max_consultas_modelo: int = 12  # llamadas a la herramienta de identificación por pedido
    max_replanes: int = 1  # rondas de replanificación

    # Reglas de entrada y salida
    max_caracteres: int = 300
    umbral_enrutador: float = 0.6
    cantidad_por_defecto: int = 8
    cantidad_minima: int = 3
    cantidad_maxima: int = 15
    max_secciones: int = 3
    min_palabras_en_comun: int = 2

    ruta_auditoria: Path = RAIZ / "salidas" / "auditoria.jsonl"

    @classmethod
    def desde_entorno(cls) -> "ConfigAgente":
        load_dotenv(RAIZ / ".env")
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            modelos=_lista(os.getenv("GEMINI_MODELOS", MODELOS_POR_DEFECTO)),
            modelos_rapidos=_lista(
                os.getenv("GEMINI_MODELOS_RAPIDOS", MODELOS_RAPIDOS_POR_DEFECTO)
            ),
            timeout_s=float(os.getenv("GEMINI_TIMEOUT_S", "25")),
            ruta_auditoria=Path(
                os.getenv("AGENTE_AUDITORIA", RAIZ / "salidas" / "auditoria.jsonl")
            ),
        )
