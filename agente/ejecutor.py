"""Patrón 2, Plan-and-Execute (parte «ejecución»): corre cada sección del plan con la herramienta.

La ejecución es código, no LLM: llamar a la herramienta y filtrar es mecánico, y así cada pedido
gasta menos llamadas al LLM (importante con la capa gratis). Filtro de reglas: una candidata pasa
si comparte al menos N palabras de contenido con la consulta.
"""

from dataclasses import dataclass

from agente.auditoria import Auditoria
from agente.herramientas import Candidata, HerramientaIdentificar


class TopeAlcanzadoError(Exception):
    """Se llegó al máximo de llamadas permitido (herramienta o LLM)."""


@dataclass
class Encontrada:
    seccion: str
    candidata: Candidata


class Ejecutor:
    def __init__(
        self,
        herramienta: HerramientaIdentificar,
        auditoria: Auditoria,
        max_consultas: int,
        min_palabras: int,
    ):
        self.herramienta = herramienta
        self.auditoria = auditoria
        self.max_consultas = max_consultas
        self.min_palabras = min_palabras

    def ejecutar(self, seccion: str, consultas: list[str], excluidas: set) -> list[Encontrada]:
        """Candidatas nuevas de una sección. `excluidas`: (titulo, artista) ya elegidas."""
        encontradas: dict[tuple[str, str], Encontrada] = {}
        for consulta in consultas:
            if self.herramienta.llamadas >= self.max_consultas:
                self.auditoria.registrar(
                    "tope",
                    f"Tope de {self.max_consultas} consultas al modelo",
                    recurso="herramienta",
                    maximo=self.max_consultas,
                )
                raise TopeAlcanzadoError("herramienta")
            candidatas = self.herramienta.ejecutar(consulta)  # ServicioError sube al agente
            pasan = []
            for c in candidatas:
                clave = (c.titulo, c.artista)
                if clave in excluidas or clave in encontradas:
                    continue
                if len(c.palabras_en_comun) >= self.min_palabras:
                    encontradas[clave] = Encontrada(seccion, c)
                    pasan.append(c.titulo)
            resumen = f"«{consulta}» → {len(pasan)} de {len(candidatas)} pasan"
            self.auditoria.registrar(
                "herramienta",
                f"{self.herramienta.nombre}: {resumen}",
                herramienta=self.herramienta.nombre,
                seccion=seccion,
                consulta=consulta,
                resultado=[
                    {
                        "titulo": c.titulo,
                        "artista": c.artista,
                        "probabilidad": c.probabilidad,
                        "palabras": c.palabras_en_comun,
                    }
                    for c in candidatas
                ],
                pasan_reglas=pasan,
            )
        return list(encontradas.values())
