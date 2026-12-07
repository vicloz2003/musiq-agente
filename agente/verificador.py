"""Verificación del Plan-and-Execute: el LLM decide qué candidatas encajan de verdad en su sección.

Solo ve título, artista y las palabras en común (no la letra). Una sola llamada juzga todas las
secciones de una ronda. Lo que no encaja se descarta; si una sección queda corta, se replanifica.
"""

from agente.ejecutor import Encontrada
from agente.esquemas import Juicio

SISTEMA = """Eres un curador exigente. Verificas una playlist: para cada canción tienes la sección
donde se quiere poner, el título, el artista y las palabras de su letra que coincidieron con la
búsqueda.

Marca encaja=true solo si se cumplen las dos condiciones:
1. Al menos una de las palabras en común es propia del tema de la sección (por ejemplo, para
   desamor: olvidar, llorar, adiós, extrañar, mentiras; para fiesta: bailar, disco, perrear).
   Palabras que sirven para cualquier tema (salir, amigos, fotos, noche, terminar) no bastan.
2. El título no contradice el tema (una canción titulada «Desnúdate» no es de desamor).
Ante la duda, marca false: es mejor una playlist más corta que una con canciones que no encajan.
Devuelve un veredicto por cada id."""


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
