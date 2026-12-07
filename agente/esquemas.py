"""Esquemas de las salidas estructuradas del LLM y de la respuesta del agente.

Los esquemas del LLM no llevan restricciones (mínimos, máximos): Gemini no las admite todas.
Esos límites los aplica el código (ValidadorPlan), no el modelo.
"""

from typing import Literal

from pydantic import BaseModel, Field

# ---------- Salidas del LLM ----------


class Ruta(BaseModel):
    ruta: Literal["playlist", "aclarar", "fuera_de_alcance"]
    confianza: float
    motivo: str


class Seccion(BaseModel):
    nombre: str
    cantidad: int
    consultas: list[str]


class Plan(BaseModel):
    titulo: str
    secciones: list[Seccion]


class Veredicto(BaseModel):
    id: int
    encaja: bool


class Juicio(BaseModel):
    veredictos: list[Veredicto]


class NuevasConsultas(BaseModel):
    consultas: list[str]


# ---------- Respuesta del agente ----------


class Cancion(BaseModel):
    titulo: str
    artista: str
    seccion: str
    probabilidad: float
    palabras_en_comun: list[str]
    enlace: str


class Paso(BaseModel):
    """Resumen de un evento de la auditoría, para mostrarlo en la interfaz."""

    evento: str
    detalle: str


class RespuestaAgente(BaseModel):
    turno: str
    ruta: Literal["playlist", "aclarar", "fuera_de_alcance", "error"]
    mensaje: str
    titulo: str | None = None
    secciones: list[str] = Field(default_factory=list)
    canciones: list[Cancion] = Field(default_factory=list)
    completa: bool = True
    pasos: list[Paso] = Field(default_factory=list)
    llamadas_llm: int = 0
    consultas_modelo: int = 0
    tokens: int = 0
    segundos: float = 0.0
