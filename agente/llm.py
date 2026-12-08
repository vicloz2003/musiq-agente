"""Clientes del LLM.

- ClienteGemini: Gemini con salida estructurada (Pydantic), reintentos y modelos de respaldo.
  La capa gratis responde a veces 429/503 o tarda: si un modelo falla se pasa al siguiente.
  Como en el Plan-and-Execute de la clase, planificar y replanificar usan el modelo grande;
  enrutar y verificar, el rápido.
- ClienteGuion: doble de prueba que devuelve respuestas fijas, en orden. Las pruebas corren sin
  clave, sin red y sin gastar cuota.
"""

import time
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

# Errores que vale la pena reintentar: cuota, saturación o caída momentánea.
REINTENTABLES = {408, 429, 500, 502, 503, 504}

# Etapas baratas y frecuentes: clasificar el pedido y juzgar el resultado de cada búsqueda.
ETAPAS_RAPIDAS = frozenset({"enrutar", "verificar"})


def tipo_modelo(etapa: str) -> str:
    """«rápido» para enrutar y verificar; «grande» para planificar y replanificar."""
    return "rápido" if etapa in ETAPAS_RAPIDAS else "grande"


class LLMError(Exception):
    """El LLM no respondió (todos los modelos fallaron) o respondió algo inválido."""


class ClienteLLM(Protocol):
    llamadas: int
    tokens: int

    def estructurado(self, etapa: str, sistema: str, prompt: str, esquema: type[T]) -> T: ...


class ClienteGemini:
    def __init__(
        self,
        api_key: str,
        modelos: list[str],
        timeout_s: float = 25.0,
        reintentos_por_modelo: int = 2,
        pausa_s: float = 2.0,
        razonamiento: str | None = "low",
        modelos_rapidos: list[str] | None = None,
    ):
        from google import genai
        from google.genai import types

        self._types = types
        self._cliente = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_s * 1000))
        )
        self.modelos = modelos  # modelo grande y sus respaldos
        self.modelos_rapidos = modelos_rapidos or modelos
        self.reintentos = reintentos_por_modelo
        self.pausa_s = pausa_s
        # Razonamiento bajo: con el de por defecto una respuesta tardaba ~30 s en vez de ~3 s.
        self.razonamiento = razonamiento
        self.llamadas = 0
        self.tokens = 0
        self.ultimo_modelo: str | None = None
        self.fallos_ultima: list[str] = []  # fallos de la última llamada, para la auditoría

    def _config(self, sistema: str, esquema, con_razonamiento: bool):
        extra = {}
        if con_razonamiento and self.razonamiento:
            extra["thinking_config"] = self._types.ThinkingConfig(thinking_level=self.razonamiento)
        return self._types.GenerateContentConfig(
            system_instruction=sistema,
            temperature=0.2,
            response_mime_type="application/json",
            response_schema=esquema,
            **extra,
        )

    def modelos_para(self, etapa: str) -> list[str]:
        return self.modelos_rapidos if tipo_modelo(etapa) == "rápido" else self.modelos

    def estructurado(self, etapa: str, sistema: str, prompt: str, esquema: type[T]) -> T:
        self.fallos_ultima = []
        self.ultimo_modelo = None
        for modelo in self.modelos_para(etapa):
            con_razonamiento = True
            intento = 0
            while intento < self.reintentos:
                self.llamadas += 1
                config = self._config(sistema, esquema, con_razonamiento)
                try:
                    respuesta = self._cliente.models.generate_content(
                        model=modelo, contents=prompt, config=config
                    )
                except Exception as error:  # noqa: BLE001 - se clasifica abajo
                    codigo = getattr(error, "code", None)
                    self.fallos_ultima.append(f"{modelo} {codigo or type(error).__name__}")
                    if codigo == 400 and con_razonamiento and self.razonamiento:
                        con_razonamiento = False  # el modelo no acepta ese razonamiento
                        continue
                    if codigo == 429 or (codigo is not None and codigo not in REINTENTABLES):
                        break  # sin cuota o modelo inexistente: se pasa al siguiente
                    intento += 1
                    if intento < self.reintentos:
                        time.sleep(self.pausa_s * intento)
                    continue
                uso = getattr(respuesta, "usage_metadata", None)
                self.tokens += getattr(uso, "total_token_count", 0) or 0
                self.ultimo_modelo = modelo
                return self._parsear(respuesta, esquema, etapa)
        raise LLMError(f"El LLM no respondió en la etapa «{etapa}»")

    @staticmethod
    def _parsear(respuesta, esquema: type[T], etapa: str) -> T:
        if isinstance(respuesta.parsed, esquema):
            return respuesta.parsed
        try:
            return esquema.model_validate_json(respuesta.text or "")
        except ValueError as error:
            raise LLMError(f"Respuesta inválida del LLM en la etapa «{etapa}»") from error


class ClienteGuion:
    """Doble de prueba: cada llamada consume la siguiente respuesta del guion.

    Una respuesta puede ser un modelo Pydantic o una excepción (para simular fallas).
    """

    def __init__(self, respuestas: list[BaseModel | Exception]):
        self.respuestas = list(respuestas)
        self.llamadas = 0
        self.tokens = 0
        self.ultimo_modelo = "guion"
        self.fallos_ultima: list[str] = []
        self.etapas: list[str] = []
        self.prompts: list[str] = []

    def estructurado(self, etapa: str, sistema: str, prompt: str, esquema: type[T]) -> T:
        self.llamadas += 1
        self.etapas.append(etapa)
        self.prompts.append(prompt)
        if not self.respuestas:
            raise AssertionError(f"El guion no tiene respuesta para la etapa «{etapa}»")
        respuesta = self.respuestas.pop(0)
        if isinstance(respuesta, Exception):
            raise respuesta
        if not isinstance(respuesta, esquema):
            raise AssertionError(f"Etapa «{etapa}»: se esperaba {esquema.__name__}")
        return respuesta
