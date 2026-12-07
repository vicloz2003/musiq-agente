"""Verificación del Plan-and-Execute: el LLM decide qué candidatas encajan de verdad en su sección.

Solo ve título, artista y las palabras en común (no la letra). Una sola llamada juzga todas las
secciones de una ronda. Lo que no encaja se descarta; si una sección queda corta, se replanifica.
"""

from agente.ejecutor import Encontrada
from agente.esquemas import Juicio

SISTEMA = """Verificas una playlist. Para cada canción tienes la sección donde se quiere poner,
el título, el artista y las palabras de la letra que coincidieron con la búsqueda.
Marca encaja=true solo si esas pistas indican de verdad el tema de la sección. Si las palabras son
genéricas o el título contradice el tema, marca false. Devuelve un veredicto por cada id."""


class Verificador:
    def __init__(self, llamar_llm):
        self.llamar_llm = llamar_llm

    def juzgar(self, pedido: str, encontradas: list[Encontrada]) -> list[Encontrada]:
        if not encontradas:
            return []
        lineas = [
            f"{i}. [{e.seccion}] {e.candidata.titulo} — {e.candidata.artista} | "
            f"coinciden: {', '.join(e.candidata.palabras_en_comun)}"
            for i, e in enumerate(encontradas)
        ]
        prompt = f"Pedido: {pedido}\nCanciones:\n" + "\n".join(lineas)
        juicio = self.llamar_llm("verificar", SISTEMA, prompt, Juicio)
        aceptadas = {v.id for v in juicio.veredictos if v.encaja}
        return [e for i, e in enumerate(encontradas) if i in aceptadas]
