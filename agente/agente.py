"""El agente: Router → (Plan-and-Execute | aclarar | fuera de alcance).

Flujo de un pedido de playlist:
  1. validar la entrada (código)
  2. enrutar (LLM, Router)
  3. planificar secciones y consultas (LLM) y validar el plan (código)
  4. ejecutar cada sección con la herramienta identificar_por_letra (modelo real de Musiq)
  5. verificar las candidatas (LLM)
  6. replanificar las secciones cortas, como máximo `max_replanes` rondas (LLM)
  7. responder; si faltan canciones, decirlo en vez de rellenar

Topes por pedido: llamadas al LLM y consultas a la herramienta. Todo queda en la auditoría.
"""

import time
from urllib.parse import quote_plus

from agente.auditoria import Auditoria
from agente.config import ConfigAgente
from agente.ejecutor import Ejecutor, Encontrada, TopeAlcanzadoError
from agente.enrutador import Enrutador
from agente.esquemas import Cancion, RespuestaAgente
from agente.herramientas import HerramientaIdentificar, IndiceLetras, ServicioError
from agente.llm import ClienteLLM, LLMError, tipo_modelo
from agente.planificador import Planificador, PlanInvalidoError, ValidadorPlan, cantidad_pedida
from agente.verificador import Verificador

MENSAJE_ACLARAR = (
    "¿De qué quieres la playlist? Dime un tema, una emoción o una situación, por ejemplo: "
    "«desamor», «para motivarme en el gimnasio» o «que empiece triste y termine con fiesta»."
)
MENSAJE_FUERA = (
    "Eso no lo puedo hacer. Solo conozco la letra de las canciones del catálogo: no sé de ritmo, "
    "género, año ni audio, y no comparto letras completas. Sí puedo armarte una playlist por "
    "tema, emoción o situación."
)
MENSAJE_SIN_LLM = (
    "El asistente no puede responder ahora porque el servicio de IA (Gemini) no respondió. "
    "Intenta de nuevo en unos segundos."
)
MENSAJE_SIN_MODELO = (
    "El servicio de identificación de canciones no está disponible, así que no puedo buscar "
    "canciones ahora. No invento una playlist sin el modelo: intenta más tarde."
)


class MensajeInvalidoError(ValueError):
    """La entrada no cumple las reglas (vacía o demasiado larga)."""


def validar_mensaje(mensaje: str, max_caracteres: int) -> str:
    limpio = " ".join((mensaje or "").split())
    if not limpio:
        raise MensajeInvalidoError("Escribe qué playlist quieres")
    if len(limpio) > max_caracteres:
        raise MensajeInvalidoError(f"El mensaje no puede pasar de {max_caracteres} caracteres")
    return limpio


def enlace_youtube(titulo: str, artista: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(f'{titulo} {artista}')}"


class AgenteMusiq:
    def __init__(self, llm: ClienteLLM, servicio, config: ConfigAgente, indice=None):
        self.llm = llm
        self.servicio = servicio  # el Predictor de Musiq (None si el modelo no está cargado)
        self.config = config
        self._indice = indice

    def _indice_letras(self):
        if self._indice is None and self.servicio is not None:
            self._indice = IndiceLetras(self.servicio)
        return self._indice

    # ------------------------------------------------------------------ entrada pública

    def atender(self, mensaje: str, anterior: str | None = None) -> RespuestaAgente:
        """Atiende un pedido. `anterior`: el pedido previo si el agente había pedido aclarar."""
        cfg = self.config
        texto = validar_mensaje(mensaje, cfg.max_caracteres)
        pedido = texto
        if anterior:
            pedido = validar_mensaje(f"{anterior}. {texto}", cfg.max_caracteres * 2)

        auditoria = Auditoria(cfg.ruta_auditoria)
        inicio = time.time()
        llamadas_llm = {"n": 0}
        tokens_antes = self.llm.tokens

        def llamar_llm(etapa, sistema, prompt, esquema):
            if llamadas_llm["n"] >= cfg.max_llamadas_llm:
                auditoria.registrar(
                    "tope",
                    f"Tope de {cfg.max_llamadas_llm} llamadas al LLM",
                    recurso="llm",
                    maximo=cfg.max_llamadas_llm,
                )
                raise TopeAlcanzadoError("llm")
            llamadas_llm["n"] += 1
            try:
                return self.llm.estructurado(etapa, sistema, prompt, esquema)
            finally:
                modelo = getattr(self.llm, "ultimo_modelo", None)
                tipo = tipo_modelo(etapa)
                auditoria.registrar(
                    "llm",
                    f"{etapa.capitalize()} con el modelo {tipo} ({modelo})" if modelo else "",
                    etapa=etapa,
                    tipo=tipo,
                    modelo=modelo,
                    fallos=list(getattr(self.llm, "fallos_ultima", [])),
                )

        herramienta = HerramientaIdentificar(self.servicio, self._indice_letras())
        auditoria.registrar("pedido", f"Pedido: «{pedido}»", mensaje=texto, anterior=anterior)

        try:
            respuesta = self._resolver(pedido, auditoria, llamar_llm, herramienta)
        except LLMError as error:
            auditoria.registrar("error", "El LLM no respondió", tipo="llm", detalle=str(error))
            respuesta = RespuestaAgente(
                turno=auditoria.turno, ruta="error", mensaje=MENSAJE_SIN_LLM, completa=False
            )
        except ServicioError as error:
            auditoria.registrar(
                "error", "Falló el servicio de predicción", tipo="prediccion", detalle=str(error)
            )
            respuesta = RespuestaAgente(
                turno=auditoria.turno, ruta="error", mensaje=MENSAJE_SIN_MODELO, completa=False
            )

        respuesta.pasos = auditoria.pasos
        respuesta.llamadas_llm = llamadas_llm["n"]
        respuesta.consultas_modelo = herramienta.llamadas
        respuesta.tokens = self.llm.tokens - tokens_antes
        respuesta.segundos = round(time.time() - inicio, 1)
        auditoria.registrar(
            "respuesta",
            ruta=respuesta.ruta,
            mensaje=respuesta.mensaje,
            canciones=[f"{c.titulo} — {c.artista}" for c in respuesta.canciones],
            completa=respuesta.completa,
            llamadas_llm=respuesta.llamadas_llm,
            consultas_modelo=respuesta.consultas_modelo,
            tokens=respuesta.tokens,
            segundos=respuesta.segundos,
        )
        return respuesta

    # ------------------------------------------------------------------ rutas

    def _resolver(self, pedido, auditoria, llamar_llm, herramienta) -> RespuestaAgente:
        cfg = self.config
        ruta, forzada = Enrutador(llamar_llm, cfg.umbral_enrutador).clasificar(pedido)
        auditoria.registrar(
            "ruta",
            f"Ruta «{ruta.ruta}» (confianza {ruta.confianza:.2f}): {ruta.motivo}",
            ruta=ruta.ruta,
            confianza=ruta.confianza,
            motivo=ruta.motivo,
            forzada=forzada,
        )
        if ruta.ruta == "aclarar":
            return RespuestaAgente(turno=auditoria.turno, ruta="aclarar", mensaje=MENSAJE_ACLARAR)
        if ruta.ruta == "fuera_de_alcance":
            return RespuestaAgente(
                turno=auditoria.turno, ruta="fuera_de_alcance", mensaje=MENSAJE_FUERA
            )
        return self._armar_playlist(pedido, auditoria, llamar_llm, herramienta)

    def _armar_playlist(self, pedido, auditoria, llamar_llm, herramienta) -> RespuestaAgente:
        cfg = self.config
        total, ajustada = cantidad_pedida(
            pedido, cfg.cantidad_por_defecto, cfg.cantidad_minima, cfg.cantidad_maxima
        )
        planificador = Planificador(llamar_llm, ValidadorPlan(cfg.max_secciones))
        try:
            plan, avisos = planificador.proponer(pedido, total)
        except PlanInvalidoError as error:
            auditoria.registrar("error", str(error), tipo="plan")
            return RespuestaAgente(
                turno=auditoria.turno, ruta="aclarar", mensaje=MENSAJE_ACLARAR, completa=False
            )
        auditoria.registrar(
            "plan",
            f"Plan «{plan.titulo}»: "
            + ", ".join(f"{s.nombre} ({s.cantidad})" for s in plan.secciones),
            titulo=plan.titulo,
            total=total,
            avisos=avisos,
            secciones=[s.model_dump() for s in plan.secciones],
        )

        ejecutor = Ejecutor(
            herramienta, auditoria, cfg.max_consultas_modelo, cfg.min_palabras_en_comun
        )
        verificador = Verificador(llamar_llm)
        elegidas: dict[str, list[Encontrada]] = {s.nombre: [] for s in plan.secciones}
        usadas = {s.nombre: list(s.consultas) for s in plan.secciones}
        pendientes = {s.nombre: s.consultas for s in plan.secciones}
        por_nombre = {s.nombre: s for s in plan.secciones}
        tope = False

        for ronda in range(cfg.max_replanes + 1):
            try:
                # Ejecutar las secciones pendientes.
                candidatas = []
                excluidas = {
                    (e.candidata.titulo, e.candidata.artista)
                    for lista in elegidas.values()
                    for e in lista
                }
                for nombre, consultas in pendientes.items():
                    nuevas = ejecutor.ejecutar(nombre, consultas, excluidas)
                    excluidas |= {(e.candidata.titulo, e.candidata.artista) for e in nuevas}
                    candidatas += nuevas
                # Verificar todo lo encontrado en esta ronda (una sola llamada).
                aceptadas = verificador.juzgar(pedido, candidatas)
                auditoria.registrar(
                    "verificacion",
                    f"Ronda {ronda + 1}: {len(aceptadas)} de {len(candidatas)} encajan",
                    ronda=ronda + 1,
                    aceptadas=[e.candidata.titulo for e in aceptadas],
                    descartadas=[e.candidata.titulo for e in candidatas if e not in aceptadas],
                )
                for e in aceptadas:
                    if len(elegidas[e.seccion]) < por_nombre[e.seccion].cantidad:
                        elegidas[e.seccion].append(e)

                cortas = [s for s in plan.secciones if len(elegidas[s.nombre]) < s.cantidad]
                if not cortas or ronda == cfg.max_replanes:
                    break
                # Replanificar solo las secciones que quedaron cortas.
                pendientes = {}
                for s in cortas:
                    nuevas = planificador.nuevas_consultas(pedido, s, usadas[s.nombre])
                    if nuevas:
                        pendientes[s.nombre] = nuevas
                        usadas[s.nombre] += nuevas
                auditoria.registrar(
                    "replan",
                    "Replanificación: "
                    + ", ".join(
                        f"{n} faltan {por_nombre[n].cantidad - len(elegidas[n])}"
                        for n in pendientes
                    ),
                    secciones={n: c for n, c in pendientes.items()},
                )
                if not pendientes:
                    break
            except TopeAlcanzadoError:
                tope = True
                break

        return self._respuesta_playlist(plan, elegidas, total, ajustada, tope, auditoria)

    def _respuesta_playlist(self, plan, elegidas, total, ajustada, tope, auditoria):
        canciones = [
            Cancion(
                titulo=e.candidata.titulo,
                artista=e.candidata.artista,
                seccion=s.nombre,
                probabilidad=e.candidata.probabilidad,
                palabras_en_comun=e.candidata.palabras_en_comun,
                enlace=enlace_youtube(e.candidata.titulo, e.candidata.artista),
            )
            for s in plan.secciones
            for e in elegidas[s.nombre]
        ]
        completa = len(canciones) >= total
        partes = []
        if not canciones:
            partes.append(
                "No encontré canciones del catálogo cuya letra hable de eso. "
                "Prueba con otro tema o descríbelo con otras palabras."
            )
        else:
            cuantas = "1 canción" if len(canciones) == 1 else f"{len(canciones)} canciones"
            partes.append(
                f"Armé «{plan.titulo}» con {cuantas}"
                + (f" en {len(plan.secciones)} partes." if len(plan.secciones) > 1 else ".")
            )
        if ajustada:
            partes.append(
                f"Puedo armar entre {self.config.cantidad_minima} y "
                f"{self.config.cantidad_maxima} canciones: busqué {total}."
            )
        if canciones and not completa:
            faltan = [
                f"{s.nombre} ({len(elegidas[s.nombre])} de {s.cantidad})"
                for s in plan.secciones
                if len(elegidas[s.nombre]) < s.cantidad
            ]
            partes.append(
                "No llegué a todas las que pediste: " + ", ".join(faltan) + ". "
                "El catálogo no tiene más letras que encajen y prefiero no rellenar."
            )
        if tope:
            partes.append("Me detuve al llegar al límite de búsquedas por pedido.")
        return RespuestaAgente(
            turno=auditoria.turno,
            ruta="playlist",
            mensaje=" ".join(partes),
            titulo=plan.titulo,
            secciones=[s.nombre for s in plan.secciones],
            canciones=canciones,
            completa=completa,
        )
