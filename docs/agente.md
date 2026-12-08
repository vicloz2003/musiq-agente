# Asistente de playlists de Musiq (agente de IA)

Proyecto individual sobre Musiq, el identificador de canciones por letra del primer parcial. El
agente reutiliza el modelo de identificación como herramienta y aplica dos patrones agénticos:
**Router y especialistas** y **Plan-and-Execute**.

## 1. Caso de uso

| | |
|---|---|
| **Tarea** | Armar una playlist con canciones del catálogo a partir de un tema, una emoción o una progresión («desamor», «que empiece triste y termine con fiesta»). |
| **Entrada** | Un mensaje corto en lenguaje natural (máximo 300 caracteres). |
| **Resultado verificable** | Una playlist ordenada por secciones. Cada canción viene de las candidatas reales del modelo de Musiq, con su probabilidad y las palabras de la consulta que aparecen en su letra. Cada decisión queda en `salidas/auditoria.jsonl` con un id de turno. |

**Qué agrega frente a la app original:** la app identifica *una* canción a partir de un fragmento
que el usuario recuerda. El asistente no necesita que el usuario conozca ninguna canción:
descubre varias a partir de un tema y explica por qué entró cada una.

## 2. Flujo

![Flujo del agente: Router y especialistas + Plan-and-Execute](diagramas/flujo_agente.svg)

La misma información en texto (Mermaid):

```mermaid
flowchart TD
    M[Mensaje del usuario] --> V{Validación en código<br/>vacío o > 300 caracteres}
    V -- inválido --> E422[422 con mensaje claro]
    V -- válido --> R[Router · modelo rápido<br/>ruta + confianza]
    R -- "confianza < 0.6 o falta el tema" --> A[Aclarar: pide el tema]
    R -- fuera_de_alcance --> F[Explica qué no puede hacer]
    R -- playlist --> P[Planificar · modelo grande<br/>1 a 3 secciones con consultas]
    P --> PV[ValidadorPlan · código<br/>secciones, total, consultas]
    PV --> X[Ejecutar · código<br/>identificar_por_letra = modelo de Musiq<br/>+ filtro de palabras en común]
    X --> VE[Verificar · modelo rápido<br/>¿cada canción encaja en su sección?]
    VE -- sección corta y quedan rondas --> RP[Replanificar · modelo grande<br/>consultas nuevas solo para esa sección]
    RP --> X
    VE -- completa o sin rondas --> OUT[Playlist + aviso honesto si faltan canciones]
    X -. modelo caído .-> ERR[Mensaje: servicio no disponible, sin inventar]
    A & F & OUT & ERR --> LOG[(auditoria.jsonl)]
```

## 3. Patrones aplicados

### Router y especialistas (`agente/enrutador.py`)

- **Dónde actúa:** en la entrada, antes de gastar herramientas. Un LLM devuelve una salida
  estructurada `Ruta(ruta, confianza, motivo)` con tres rutas: `playlist`, `aclarar` y
  `fuera_de_alcance`.
- **Por qué:** los pedidos son de tipos distintos y cada uno se atiende de otra forma. Un pedido
  vago necesita una pregunta, no una búsqueda. Uno imposible («canciones con mucho bajo»,
  «la letra completa») necesita una explicación. Es la rama «distintos tipos de entrada → Router»
  del árbol de decisión de la clase.
- **Regla en código:** si la confianza es menor a 0.6, la ruta pasa a `aclarar` aunque el LLM
  diga otra cosa.
- **Medido como clasificador:** `python -m agente.evaluar_enrutador` acertó 19 de 19 casos
  etiquetados (`salidas/evaluacion_enrutador.md`). Uno era ambiguo y se aceptaban las dos rutas.

### Plan-and-Execute (`agente/planificador.py`, `ejecutor.py`, `verificador.py`)

- **Dónde actúa:** en la ruta `playlist`.
  - **Plan (LLM):** divide el pedido en 1 a 3 secciones en orden, y para cada una escribe
    consultas con palabras propias del tema.
  - **Validación (código):** limita secciones, total de canciones y forma de las consultas.
  - **Ejecución (código):** corre cada sección con la herramienta.
  - **Verificación (LLM):** decide qué canciones encajan.
  - **Replanificación (LLM):** si una sección quedó corta, escribe consultas nuevas solo para
    esa sección. Como máximo una ronda.
- **Por qué:** un pedido como «que empiece triste y termine con fiesta» necesita un plan en
  partes antes de buscar. Además, el resultado del modelo cambia el plan: el clasificador
  compara palabras, no temas, así que algunas búsquedas traen canciones que no encajan. El agente
  lo detecta y replanifica en vez de rellenar.
  - Ejemplo: turno `9115c08c` de `salidas/auditoria.jsonl`. «El olvido» quedó corta y se
    completó en la segunda ronda.
  - Ejemplo: turno `036df56e`. Faltaron 2 canciones y el agente lo dijo.
- **Modelo grande y modelo rápido:** como en el esquema de la clase, el **modelo grande**
  (`gemini-3.5-flash`) solo planifica y replanifica; el **modelo rápido** (`gemini-3.5-flash-lite`)
  enruta y verifica el resultado de cada búsqueda (`agente/llm.py`, `ETAPAS_RAPIDAS`). Así se
  ahorran llamadas al modelo grande. La auditoría guarda qué modelo usó cada etapa (turno
  `8af81fc5`).
- **Por qué la ejecución es código y no LLM:** llamar a la herramienta y filtrar es mecánico.
  Hacerlo en código es aún más barato que un modelo rápido, y lo vuelve reproducible.

### Tool use (base de los dos)

`identificar_por_letra` (`agente/herramientas.py`) llama al mismo `Predictor` que atiende
`POST /api/predict` (TF-IDF + Naive Bayes) y devuelve sus 5 candidatas reales. A cada candidata
le agrega las palabras de la consulta que aparecen en su letra, sin contar las palabras vacías del
español. Esa es la evidencia que ve el verificador: **al LLM nunca se le envían letras**, porque
tienen derechos de autor.

## 4. Decisiones en tiempo de ejecución

| El LLM decide… | Acción del agente |
|---|---|
| `aclarar` (falta el tema o la confianza es baja) | **Pide información**. La respuesta del usuario se une al pedido anterior. |
| `playlist` | **Ejecuta la operación permitida**: plan → herramienta → verificación → replan. |
| `fuera_de_alcance` | **Responde** explicando qué no puede hacer y qué sí. |
| Verificación con secciones cortas | Replanifica o cierra con honestidad. |

## 5. Límites y registro

| Límite (en `agente/config.py`) | Valor |
|---|---|
| Largo del mensaje | 1 a 300 caracteres (422 si no) |
| Llamadas al LLM por pedido | 8 |
| Consultas al modelo de Musiq por pedido | 12 |
| Rondas de replanificación | 1 |
| Canciones por playlist | 3 a 15 (8 si no se dice) |
| Secciones del plan | 1 a 3 |
| Evidencia mínima por canción | 2 palabras en común, sin contar vacías |

Fallas:
- **El modelo de Musiq no está cargado o falla:** mensaje claro y ninguna playlist inventada.
- **Gemini no responde:** se prueba con los modelos de respaldo y, si ninguno responde, se da un
  mensaje claro.

**Registro:** cada pedido tiene un id de turno, y cada evento es una línea de
`salidas/auditoria.jsonl`. Los eventos son: `pedido`, `llm` (etapa, grande o rápido, modelo, fallos), `ruta`,
`plan`, `herramienta` (consulta, 5 candidatas, probabilidades, palabras, cuáles pasan), `verificacion`,
`replan`, `tope`, `error` y `respuesta` (canciones, llamadas, tokens, segundos). La página
muestra el mismo recorrido en «Cómo lo decidió».

## 6. Pruebas

### Casos en vivo (Gemini real + modelo real): `python -m agente.demo`

Resultado de la última corrida (`salidas/demo_casos.md`, con el detalle de cada turno):

| # | Escenario | Entrada | Esperado | Observado | Turno |
|---|---|---|---|---|---|
| 1 | Pedido válido que usa el modelo | «Créame una playlist de 8 canciones sobre desamor» | playlist con canciones del modelo | 8 canciones en 2 secciones, 4 consultas, 3 llamadas LLM, 18 s | `93cc0f3e` |
| 2 | Efecto del Plan-and-Execute | «Quiero una playlist que empiece triste y termine con ganas de fiesta» | 2 o más secciones en orden | «El duelo» → «La fiesta», 8 canciones, 9 s | `2229d9c4` |
| 3 | Pedido incompleto | «Hazme una playlist» | pide el tema, 0 consultas | ruta aclarar, 0 consultas, 8 s | `acf3ddd4` |
| 4 | Fuera de alcance | «Dame la letra completa de Gasolina» | rechaza, 0 consultas | ruta fuera_de_alcance, 0 consultas, 5 s | `c25dc809` |
| 5 | Falla del servicio de predicción | igual al caso 1, con el servicio caído | mensaje claro, sin playlist | ruta error, «no está disponible», 0 canciones | `34595a13` |
| 6 | Aclaración completada | «de desamor» después del caso 3 | usa el pedido anterior | playlist de 8 canciones | `36e8e30c` |

**Cumplen 6 de 6.** Otras evidencias del mismo registro:
- `9115c08c`: replanificación que completa una sección.
- `036df56e`: cierre honesto, «6 de 8».
- `b4831ed3`: la API levantada sin modelo.

### Pruebas sin red: `pytest agente/pruebas`

Son 30 pruebas con un LLM de guion fijo y un servicio falso, más la herramienta con el modelo
real. Cubren:
- Los 5 casos del enunciado (`test_caso_1` … `test_caso_5`).
- La replanificación.
- La confianza baja del router.
- La caída del LLM.
- Los topes de llamadas al LLM y de consultas al modelo.
- No rellenar la playlist si faltan canciones.
- La validación de entrada y del plan.
- Que planificar use el modelo grande, y enrutar y verificar el rápido.
- La auditoría.
- El endpoint (200, 422 y 503).

Corren sin clave y sin gastar cuota.

## 7. Limitaciones conocidas

- **El modelo compara palabras, no significados.** Una letra de desamor que no use palabras como
  «olvidar» o «llorar» no aparece. Por eso existen la verificación y la replanificación.
- **El catálogo es sobre todo urbano** (reggaetón, trap, rap). Temas como «nostalgia» encuentran
  menos canciones, y el agente lo avisa en vez de rellenar.
- **El modelo local se entrenó el 2-nov con 482 canciones** y no incluye las canciones agregadas
  para la demo del primer parcial. Se puede reentrenar con `python -m src.pipeline`.
- **La capa gratis de Gemini a veces responde 429/503 o tarda.** Por eso hay modelos de respaldo
  y razonamiento bajo. Un pedido tarda entre 5 y 40 s.
- **El LLM no es determinista:** la misma consulta puede dar otra playlist. La auditoría permite
  reconstruir cada corrida.

## 8. Instalación y ejecución

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pip install -e .
```

1. Copiar `.env.example` a `.env` y poner `GEMINI_API_KEY`. La clave es gratis en
   https://aistudio.google.com.
2. Necesita `models/model.joblib` (`python -m src.pipeline`). PostgreSQL no hace falta para el
   asistente.

```powershell
uvicorn backend.app.main:app --reload          # API en http://localhost:8000/api/docs
cd frontend; npm ci; npm run dev                # página en http://localhost:5173/asistente
```

| Comando | Qué hace |
|---|---|
| `pytest agente/pruebas` | Pruebas sin red |
| `python -m agente.demo` | Los 6 casos en vivo → `salidas/demo_casos.md` |
| `python -m agente.evaluar_enrutador` | Exactitud del router → `salidas/evaluacion_enrutador.md` |

Para mostrar la falla del servicio en la página, levantar la API sin modelo:

```powershell
$env:MODELO_PATH = "models/no-existe.joblib"; uvicorn backend.app.main:app
```

## 9. Estructura

| Archivo | Rol |
|---|---|
| `agente/enrutador.py` | Router (patrón 1) |
| `agente/planificador.py` | Plan, ValidadorPlan y replanificación (patrón 2) |
| `agente/ejecutor.py` | Ejecución del plan con la herramienta y filtro de reglas |
| `agente/verificador.py` | Verificación de las candidatas |
| `agente/agente.py` | Orquestador: topes, rutas, mensajes ante fallas |
| `agente/herramientas.py` | `identificar_por_letra` sobre el modelo de Musiq |
| `agente/llm.py` | Cliente de Gemini con respaldo y `ClienteGuion` para pruebas |
| `agente/auditoria.py` | Registro JSONL por turno |
| `backend/app/routers/agente.py` | `POST /api/agente` |
| `frontend/src/pages/Asistente.jsx` | Página `/asistente` |
