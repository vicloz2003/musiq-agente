"""POST /api/agente: el asistente que arma playlists por tema con el modelo de Musiq."""

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel

from agente.agente import MensajeInvalidoError
from agente.esquemas import RespuestaAgente

router = APIRouter(prefix="/api", tags=["Asistente"])


class PedidoAgente(BaseModel):
    mensaje: str
    # El pedido anterior, cuando el asistente respondió «aclarar»: así «de desamor» completa
    # a «hazme una playlist».
    anterior: str | None = None


@router.post("/agente", response_model=RespuestaAgente)
def preguntar_al_agente(pedido: PedidoAgente, request: Request) -> RespuestaAgente:
    """Arma una playlist, pide un dato que falta o explica por qué no puede.

    Responde 503 si el asistente no está configurado (falta GEMINI_API_KEY) y 422 si el mensaje
    está vacío o es demasiado largo. Si el modelo de identificación o el LLM fallan, responde 200
    con ruta «error» y un mensaje claro.
    """
    agente = getattr(request.app.state, "agente", None)
    if agente is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "El asistente no está configurado: falta GEMINI_API_KEY en el .env",
        )
    try:
        return agente.atender(pedido.mensaje, pedido.anterior)
    except MensajeInvalidoError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
