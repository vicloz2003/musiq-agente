"""Patrón 1, Router y especialistas: clasifica el pedido antes de gastar herramientas.

- playlist: el pedido se puede atender por la letra; pasa al especialista Plan-and-Execute.
- aclarar: quiere una playlist pero no dice de qué; se le pide el dato que falta.
- fuera_de_alcance: algo que las letras no permiten (ritmo, género, año), letras completas, etc.

La regla de la confianza está en el código: por debajo del umbral se pide aclarar.
"""

from agente.esquemas import Ruta

SISTEMA = """Eres el enrutador de Musiq, un asistente que arma playlists con un catálogo de unas
480 canciones en español (sobre todo reggaetón, trap, rap y pop latino). El sistema SOLO conoce la
LETRA de cada canción: título, artista y letra. No conoce ritmo, tempo, género, instrumentos, año,
popularidad ni audio.

Clasifica el pedido del usuario en una ruta:
- playlist: pide canciones o una playlist sobre un tema, emoción, situación, historia o progresión
  que se pueda reconocer por lo que dicen las letras (desamor, fiesta, motivación, nostalgia...).
- aclarar: quiere una playlist o canciones, pero no dice de qué tema, emoción o situación.
- fuera_de_alcance: pide algo que no se puede saber por la letra (ritmo, bajo, género, año,
  artistas famosos, lo más escuchado), pide letras completas, descargas o enlaces de descarga,
  o no tiene relación con armar playlists.

Devuelve la ruta, tu confianza entre 0 y 1 y un motivo corto en español."""


class Enrutador:
    def __init__(self, llamar_llm, umbral: float):
        self.llamar_llm = llamar_llm
        self.umbral = umbral

    def clasificar(self, pedido: str) -> tuple[Ruta, bool]:
        """Devuelve la ruta final y si se forzó «aclarar» por confianza baja."""
        ruta = self.llamar_llm("enrutar", SISTEMA, f"Pedido: {pedido}", Ruta)
        if ruta.ruta != "aclarar" and ruta.confianza < self.umbral:
            return Ruta(
                ruta="aclarar",
                confianza=ruta.confianza,
                motivo=f"Confianza baja ({ruta.confianza:.2f}) para «{ruta.ruta}»",
            ), True
        return ruta, False
