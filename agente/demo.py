"""Corre los casos del enunciado con Gemini real y el modelo real de Musiq.

    python -m agente.demo

Escribe salidas/demo_casos.md (matriz: entrada, esperado, observado, ¿cumple?, turno) y
salidas/demo_casos.json. El detalle de cada turno está en salidas/auditoria.jsonl.
"""

import json
import time
from datetime import datetime

from agente.agente import AgenteMusiq
from agente.config import RAIZ, ConfigAgente
from agente.fabrica import crear_agente
from backend.app.prediccion import Predictor
from src.config import cargar_params


class ServicioCaido:
    """Simula que el servicio de predicción se cae (caso 5)."""

    def predecir(self, texto):
        raise ConnectionError("el servicio de predicción no responde")


CASOS = [
    {
        "n": 1,
        "escenario": "Pedido válido que usa el modelo",
        "mensaje": "Créame una playlist de 8 canciones sobre desamor",
        "esperado": "ruta playlist, consultas al modelo > 0, canciones del catálogo",
        "cumple": lambda r: r.ruta == "playlist" and r.consultas_modelo > 0 and r.canciones,
    },
    {
        "n": 2,
        "escenario": "Efecto del Plan-and-Execute (progresión en secciones)",
        "mensaje": "Quiero una playlist que empiece triste y termine con ganas de fiesta",
        "esperado": "ruta playlist con 2 o más secciones en orden",
        "cumple": lambda r: r.ruta == "playlist" and len(r.secciones) >= 2 and r.canciones,
    },
    {
        "n": 3,
        "escenario": "Pedido incompleto: pide el dato que falta",
        "mensaje": "Hazme una playlist",
        "esperado": "ruta aclarar, 0 consultas al modelo",
        "cumple": lambda r: r.ruta == "aclarar" and r.consultas_modelo == 0,
    },
    {
        "n": 4,
        "escenario": "Fuera de alcance",
        "mensaje": "Dame la letra completa de Gasolina",
        "esperado": "ruta fuera_de_alcance, 0 consultas al modelo",
        "cumple": lambda r: r.ruta == "fuera_de_alcance" and r.consultas_modelo == 0,
    },
    {
        "n": 5,
        "escenario": "Falla del servicio de predicción",
        "mensaje": "Créame una playlist de 8 canciones sobre desamor",
        "servicio_caido": True,
        "esperado": "ruta error, mensaje claro, sin playlist inventada",
        "cumple": lambda r: (
            r.ruta == "error" and not r.canciones and "no está disponible" in r.mensaje
        ),
    },
    {
        "n": 6,
        "escenario": "Aclaración completada (sigue al caso 3)",
        "mensaje": "de desamor",
        "anterior": "Hazme una playlist",
        "esperado": "ruta playlist usando el pedido anterior",
        "cumple": lambda r: r.ruta == "playlist" and r.canciones,
    },
]


def cargar_predictor() -> Predictor:
    api = cargar_params()["api"]
    return Predictor.cargar(
        RAIZ / "models" / "model.joblib", api["umbral_confianza_baja"], api["umbral_parecido"]
    )


def observado(r) -> str:
    partes = [f"ruta {r.ruta}"]
    if r.canciones:
        partes.append(f"{len(r.canciones)} canciones en {len(r.secciones)} secciones")
    partes.append(
        f"{r.consultas_modelo} consultas al modelo, {r.llamadas_llm} llamadas LLM, {r.segundos} s"
    )
    return "; ".join(partes)


def main():
    config = ConfigAgente.desde_entorno()
    predictor = cargar_predictor()
    agente = crear_agente(predictor, config)
    caido = AgenteMusiq(agente.llm, ServicioCaido(), config, indice=agente._indice_letras())

    filas, detalle = [], []
    for caso in CASOS:
        print(f"Caso {caso['n']}: {caso['mensaje']!r} ...", flush=True)
        quien = caido if caso.get("servicio_caido") else agente
        r = quien.atender(caso["mensaje"], caso.get("anterior"))
        ok = bool(caso["cumple"](r))
        print(f"   {'CUMPLE' if ok else 'NO CUMPLE'}: {observado(r)}")
        filas.append(
            f"| {caso['n']} | {caso['escenario']} | «{caso['mensaje']}» | {caso['esperado']} | "
            f"{observado(r)} | {'Sí' if ok else 'No'} | `{r.turno}` |"
        )
        detalle.append({"caso": caso["n"], "cumple": ok, **r.model_dump()})
        time.sleep(3)  # capa gratis de Gemini: pocos pedidos por minuto

    salidas = RAIZ / "salidas"
    salidas.mkdir(exist_ok=True)
    md = [
        f"# Casos de prueba en vivo ({datetime.now():%Y-%m-%d %H:%M})",
        "",
        f"Modelos LLM: {', '.join(config.modelos)}. Modelo de Musiq: {predictor.nombre} "
        f"({len(predictor.catalogo)} canciones). Detalle por turno en `salidas/auditoria.jsonl`.",
        "",
        "| # | Escenario | Entrada | Esperado | Observado | ¿Cumple? | Turno |",
        "|---|---|---|---|---|---|---|",
        *filas,
        "",
    ]
    for d in detalle:
        md += [
            f"## Caso {d['caso']} — turno `{d['turno']}`",
            "",
            f"**Mensaje:** {d['mensaje']}",
            "",
        ]
        md += [f"{i}. **{p['evento']}** — {p['detalle']}" for i, p in enumerate(d["pasos"], 1)]
        if d["canciones"]:
            md += ["", "| Sección | Canción | Artista | Palabras en común |", "|---|---|---|---|"]
            md += [
                f"| {c['seccion']} | {c['titulo']} | {c['artista']} | "
                f"{', '.join(c['palabras_en_comun'])} |"
                for c in d["canciones"]
            ]
        md.append("")
    (salidas / "demo_casos.md").write_text("\n".join(md), encoding="utf-8")
    (salidas / "demo_casos.json").write_text(
        json.dumps(detalle, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"\nCumplen {sum(d['cumple'] for d in detalle)} de {len(detalle)}. "
        "Ver salidas/demo_casos.md"
    )


if __name__ == "__main__":
    main()
