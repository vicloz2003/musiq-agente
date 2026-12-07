"""Patrón 2, Plan-and-Execute (parte «plan»): el LLM propone el plan y el código lo valida.

El plan divide la playlist en 1 a 3 secciones en orden (por ejemplo «triste» y luego «fiesta»).
Cada sección trae consultas: frases con palabras que aparecerían en letras de ese tema, que la
herramienta compara con el catálogo. El ValidadorPlan aplica los límites en código: cantidad de
secciones, total de canciones y forma de las consultas.
"""

import re

from agente.esquemas import NuevasConsultas, Plan, Seccion

SISTEMA_PLAN = """Planificas una playlist para Musiq. El buscador NO entiende temas: compara las
PALABRAS de una frase con las letras de unas 480 canciones en español (reggaetón, trap, rap y pop
latino actual) y devuelve las que comparten más palabras.

Divide el pedido en 1 a 3 secciones, en el orden en que deben sonar. Usa una sola sección si el
pedido es un único tema. Para cada sección:
- nombre: corto y claro (por ejemplo «La ruptura», «Volver a salir»).
- cantidad: canciones de esa sección. La suma de todas debe ser el total indicado.
- consultas: 2 frases de 8 a 14 palabras, en español coloquial, cargadas de palabras propias de
  ese tema (sustantivos y verbos como olvidar, llorar, mentiras, bailar, perrear, entrenar) y con
  poco relleno (artículos, pronombres, «nada», «después»). NO copies versos de canciones reales.
Devuelve también un título breve para la playlist."""

SISTEMA_REPLAN = """Una sección de la playlist quedó con pocas canciones: las frases usadas no
encontraron suficientes letras de ese tema. Escribe 2 frases NUEVAS de 8 a 14 palabras, en español
coloquial, con palabras distintas a las ya usadas pero del mismo tema. No copies versos reales."""


class PlanInvalidoError(Exception):
    """El plan del LLM no tiene ninguna sección utilizable."""


def cantidad_pedida(texto: str, por_defecto: int, minima: int, maxima: int) -> tuple[int, bool]:
    """Número de canciones que pide el usuario («una playlist de 12»), ajustado a los límites."""
    numero = re.search(r"\b(\d{1,3})\b", texto)
    if not numero:
        return por_defecto, False
    pedida = int(numero.group(1))
    ajustada = max(minima, min(maxima, pedida))
    return ajustada, ajustada != pedida


def limpiar_consultas(consultas: list[str], maximo: int = 3) -> list[str]:
    limpias = []
    for consulta in consultas:
        palabras = consulta.split()
        if len(palabras) >= 3:
            limpias.append(" ".join(palabras[:20]))
    return list(dict.fromkeys(limpias))[:maximo]


class ValidadorPlan:
    def __init__(self, max_secciones: int):
        self.max_secciones = max_secciones

    def validar(self, plan: Plan, total: int) -> tuple[Plan, list[str]]:
        avisos = []
        secciones = []
        for seccion in plan.secciones:
            consultas = limpiar_consultas(seccion.consultas)
            if seccion.nombre.strip() and consultas:
                secciones.append(
                    Seccion(
                        nombre=seccion.nombre.strip()[:40],
                        cantidad=max(1, seccion.cantidad),
                        consultas=consultas,
                    )
                )
        if len(secciones) > self.max_secciones:
            avisos.append(f"El plan traía {len(secciones)} secciones; se usan {self.max_secciones}")
            secciones = secciones[: self.max_secciones]
        if not secciones:
            raise PlanInvalidoError("El plan no trae secciones con consultas válidas")
        if sum(s.cantidad for s in secciones) != total:
            avisos.append(f"Cantidades ajustadas para sumar {total}")
            self._repartir(secciones, total)
        titulo = plan.titulo.strip()[:60] or "Tu playlist"
        return Plan(titulo=titulo, secciones=secciones), avisos

    @staticmethod
    def _repartir(secciones: list[Seccion], total: int) -> None:
        total = max(total, len(secciones))
        while sum(s.cantidad for s in secciones) > total:
            max(secciones, key=lambda s: s.cantidad).cantidad -= 1
        while sum(s.cantidad for s in secciones) < total:
            min(secciones, key=lambda s: s.cantidad).cantidad += 1


class Planificador:
    def __init__(self, llamar_llm, validador: ValidadorPlan):
        self.llamar_llm = llamar_llm
        self.validador = validador

    def proponer(self, pedido: str, total: int) -> tuple[Plan, list[str]]:
        prompt = f"Pedido: {pedido}\nTotal de canciones: {total}"
        plan = self.llamar_llm("planificar", SISTEMA_PLAN, prompt, Plan)
        return self.validador.validar(plan, total)

    def nuevas_consultas(self, pedido: str, seccion: Seccion, usadas: list[str]) -> list[str]:
        prompt = f"Pedido original: {pedido}\nSección: {seccion.nombre}\nFrases ya usadas: {usadas}"
        nuevas = self.llamar_llm("replanificar", SISTEMA_REPLAN, prompt, NuevasConsultas)
        return [c for c in limpiar_consultas(nuevas.consultas) if c not in usadas]
