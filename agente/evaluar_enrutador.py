"""Mide el Router como un clasificador: exactitud sobre casos etiquetados.

    python -m agente.evaluar_enrutador

Usa Gemini real (una llamada por caso) y escribe salidas/evaluacion_enrutador.md.
"""

import json
import time
from collections import Counter

from agente.config import RAIZ, ConfigAgente
from agente.enrutador import Enrutador
from agente.llm import ClienteGemini, LLMError

CASOS = RAIZ / "agente" / "datos" / "casos_enrutador.json"


def main():
    config = ConfigAgente.desde_entorno()
    llm = ClienteGemini(
        config.gemini_api_key,
        config.modelos,
        config.timeout_s,
        modelos_rapidos=config.modelos_rapidos,
    )
    enrutador = Enrutador(
        lambda etapa, s, p, e: llm.estructurado(etapa, s, p, e), config.umbral_enrutador
    )
    casos = json.loads(CASOS.read_text(encoding="utf-8"))

    filas, aciertos, confusion = [], 0, Counter()
    for caso in casos:
        aceptables = caso.get("aceptables", [caso["esperado"]])
        try:
            ruta, forzada = enrutador.clasificar(caso["mensaje"])
            obtenida, conf = ruta.ruta, f"{ruta.confianza:.2f}"
        except LLMError:
            obtenida, conf, forzada = "error_llm", "-", False
        ok = obtenida in aceptables
        aciertos += ok
        confusion[(caso["esperado"], obtenida)] += 1
        marca = "✓" if ok else "✗"
        print(
            f"{marca} {caso['mensaje'][:55]:55} esperado={caso['esperado']:16} obtenido={obtenida}"
        )
        filas.append(
            f"| {marca} | {caso['mensaje']} | {caso['esperado']} | {obtenida} | {conf} | "
            f"{'sí' if caso.get('dificil') else ''} | {'sí' if forzada else ''} |"
        )
        time.sleep(2)

    exactitud = aciertos / len(casos)
    print(f"\nExactitud: {aciertos}/{len(casos)} = {exactitud:.0%}  (modelo: {llm.ultimo_modelo})")
    md = [
        "# Evaluación del enrutador",
        "",
        f"Exactitud: **{aciertos}/{len(casos)} ({exactitud:.0%})**. Modelo: {llm.ultimo_modelo}. "
        f"Umbral de confianza: {config.umbral_enrutador}.",
        "",
        "| | Mensaje | Esperado | Obtenido | Confianza | Difícil | Aclarar forzado |",
        "|---|---|---|---|---|---|---|",
        *filas,
        "",
        "## Matriz de confusión (esperado → obtenido)",
        "",
        *[f"- {e} → {o}: {n}" for (e, o), n in sorted(confusion.items())],
    ]
    (RAIZ / "salidas").mkdir(exist_ok=True)
    (RAIZ / "salidas" / "evaluacion_enrutador.md").write_text("\n".join(md), encoding="utf-8")


if __name__ == "__main__":
    main()
