"""Clientes del LLM.

- ClienteGemini: Gemini con salida estructurada (Pydantic), reintentos y modelos de respaldo.
  La capa gratis responde a veces 429/503 o tarda: si un modelo falla se pasa al siguiente.
- ClienteGuion: doble de prueba que devuelve respuestas fijas, en orden. Las pruebas corren sin
  clave, sin red y sin gastar cuota.
"""

import time
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

# Errores que vale la pena reintentar: cuota, saturación o caída momentánea.
REINTENTABLES = {408, 429, 500, 502, 503, 504}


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
        timeout_s: float = 40.0,
        reintentos_por_modelo: int = 2,
        pausa_s: float = 2.0,
    ):
        from google import genai
        from google.genai import types

        self._types = types
        self._cliente = genai.Client(
            api_key=api_key, http_options=types.HttpOptions(timeout=int(timeout_s * 1000))
        )
        self.modelos = modelos
        self.reintentos = reintentos_por_modelo
        self.pausa_s = pausa_s
        self.llamadas = 0
        self.tokens = 0
        self.ultimo_modelo: str | None = None
        self.fallos: list[str] = []

    def estructurado(self, etapa: str, sistema: str, prompt: str, esquema: type[T]) -> T:
        config = self._types.GenerateContentConfig(
            system_instruction=sistema,
            temperature=0.2,
            response_mime_type="application/json",
            response_schema=esquema,
        )
        for modelo in self.modelos:
            for intento in range(self.reintentos):
                self.llamadas += 1
                try:
                    respuesta = self._cliente.models.generate_content(
                        model=modelo, contents=prompt, config=config
                    )
                except Exception as error:  # noqa: BLE001 - se clasifica abajo
                    codigo = getattr(error, "code", None)
                    self.fallos.append(f"{etapa}: {modelo} {codigo or type(error).__name__}")
                    if codigo is not None and codigo not in REINTENTABLES:
                        break  # 400/404: este modelo no sirve, se pasa al siguiente
                    if intento + 1 < self.reintentos:
                        time.sleep(self.pausa_s * (intento + 1))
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
        self.fallos: list[str] = []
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
