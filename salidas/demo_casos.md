# Casos de prueba en vivo (2026-12-07 14:15)

Modelos LLM: gemini-3.5-flash, gemini-3.5-flash-lite, gemini-3.1-flash-lite. Modelo de Musiq: naive_bayes (482 canciones). Detalle por turno en `salidas/auditoria.jsonl`.

| # | Escenario | Entrada | Esperado | Observado | ¿Cumple? | Turno |
|---|---|---|---|---|---|---|
| 1 | Pedido válido que usa el modelo | «Créame una playlist de 8 canciones sobre desamor» | ruta playlist, consultas al modelo > 0, canciones del catálogo | ruta playlist; 8 canciones en 2 secciones; 4 consultas al modelo, 3 llamadas LLM, 18.2 s | Sí | `93cc0f3e` |
| 2 | Efecto del Plan-and-Execute (progresión en secciones) | «Quiero una playlist que empiece triste y termine con ganas de fiesta» | ruta playlist con 2 o más secciones en orden | ruta playlist; 8 canciones en 2 secciones; 4 consultas al modelo, 3 llamadas LLM, 9.0 s | Sí | `2229d9c4` |
| 3 | Pedido incompleto: pide el dato que falta | «Hazme una playlist» | ruta aclarar, 0 consultas al modelo | ruta aclarar; 0 consultas al modelo, 1 llamadas LLM, 8.0 s | Sí | `acf3ddd4` |
| 4 | Fuera de alcance | «Dame la letra completa de Gasolina» | ruta fuera_de_alcance, 0 consultas al modelo | ruta fuera_de_alcance; 0 consultas al modelo, 1 llamadas LLM, 4.7 s | Sí | `c25dc809` |
| 5 | Falla del servicio de predicción | «Créame una playlist de 8 canciones sobre desamor» | ruta error, mensaje claro, sin playlist inventada | ruta error; 1 consultas al modelo, 2 llamadas LLM, 13.6 s | Sí | `34595a13` |
| 6 | Aclaración completada (sigue al caso 3) | «de desamor» | ruta playlist usando el pedido anterior | ruta playlist; 8 canciones en 2 secciones; 4 consultas al modelo, 3 llamadas LLM, 10.2 s | Sí | `36e8e30c` |

## Caso 1 — turno `93cc0f3e`

**Mensaje:** Armé «Llantos y Mentiras» con 8 canciones en 2 partes.

1. **pedido** — Pedido: «Créame una playlist de 8 canciones sobre desamor»
2. **ruta** — Ruta «playlist» (confianza 1.00): El usuario pide una playlist sobre un tema reconocible en las letras como el desamor.
3. **plan** — Plan «Llantos y Mentiras»: La ruptura (4), Superar el dolor (4)
4. **herramienta** — identificar_por_letra: «llorar noches enteras recordando tus mentiras y falsas promesas» → 5 de 5 pasan
5. **herramienta** — identificar_por_letra: «sufrir desamor olvidando besos tristes dejados en olvido» → 5 de 5 pasan
6. **herramienta** — identificar_por_letra: «borrar contacto perdiendo esperanza curando heridas del pasado» → 3 de 5 pasan
7. **herramienta** — identificar_por_letra: «aprender llorar sola buscando paz tras fuerte decepcion» → 5 de 5 pasan
8. **verificacion** — Ronda 1: 14 de 18 encajan

| Sección | Canción | Artista | Palabras en común |
|---|---|---|---|
| La ruptura | Más Promesas | El Chulo | llorar, mentiras, falsas, promesas |
| La ruptura | Wannabes | Chirie Vegas | mentiras, falsas, promesas |
| La ruptura | Mi Peor Error | El Chulo | llorar, noches, mentiras |
| La ruptura | Terapia | Silvito "El Libre" | sufrir, desamor, olvidando, tristes, dejados, olvido |
| Superar el dolor | Fin del Cuento | Kade x Prodbyrama | borrar, contacto, curando |
| Superar el dolor | Nada Que Perder | Latragam | perdiendo, esperanza, heridas |
| Superar el dolor | Alguien Llega Alguien Se Va | Alma y Vida | llorar, buscando, paz |
| Superar el dolor | Herido de Muerte | Latragam | aprender, llorar, paz |

## Caso 2 — turno `2229d9c4`

**Mensaje:** Armé «De la tristeza al perreo» con 8 canciones en 2 partes.

1. **pedido** — Pedido: «Quiero una playlist que empiece triste y termine con ganas de fiesta»
2. **ruta** — Ruta «playlist» (confianza 1.00): El usuario pide una playlist con una progresi3n emocional clara que se puede deducir a trav3s de las letras de las canciones.
3. **plan** — Plan «De la tristeza al perreo»: El duelo (4), La fiesta (4)
4. **herramienta** — identificar_por_letra: «Llorar noches enteras recordando mentiras falsas sufriendo por tu amor» → 5 de 5 pasan
5. **herramienta** — identificar_por_letra: «Duele olvidar besos tristes tomando tragos solos maldiciendo tu partida» → 5 de 5 pasan
6. **herramienta** — identificar_por_letra: «Bailar perrear toda la noche tomando botellas buscando nueva diversión» → 5 de 5 pasan
7. **herramienta** — identificar_por_letra: «Saltar gritar cantando fuerte disfrutando amigos olvidando penas bailando» → 5 de 5 pasan
8. **verificacion** — Ronda 1: 11 de 20 encajan

| Sección | Canción | Artista | Palabras en común |
|---|---|---|---|
| El duelo | Llorar 2021 Remastered Version | Sky Herrera | llorar, noches, sufriendo |
| El duelo | Game Over | J Zon | llorar, sufriendo |
| El duelo | Mi Peor Error | El Chulo | llorar, noches, mentiras, amor |
| El duelo | Más Promesas | El Chulo | llorar, mentiras, falsas, sufriendo |
| La fiesta | Reggaetón Ton | Alexis y Fido | bailar, perrear, noche, botellas |
| La fiesta | Dame La Lulu | Ovi, Badguychapo, Natanael Cano & Eladio Carrin | bailar, perrear, noche, tomando |
| La fiesta | Cuislife | Cuis Lerda | perrear, tomando, buscando |
| La fiesta | Me Dañas La Mente | Los Legendarios, Wisin & Dalex | bailar, noche |

## Caso 3 — turno `acf3ddd4`

**Mensaje:** ¿De qué quieres la playlist? Dime un tema, una emoción o una situación, por ejemplo: «desamor», «para motivarme en el gimnasio» o «que empiece triste y termine con fiesta».

1. **pedido** — Pedido: «Hazme una playlist»
2. **ruta** — Ruta «aclarar» (confianza 1.00): El usuario pide una playlist pero no especifica el tema, emoción o situación.

## Caso 4 — turno `c25dc809`

**Mensaje:** Eso no lo puedo hacer. Solo conozco la letra de las canciones del catálogo: no sé de ritmo, género, año ni audio, y no comparto letras completas. Sí puedo armarte una playlist por tema, emoción o situación.

1. **pedido** — Pedido: «Dame la letra completa de Gasolina»
2. **ruta** — Ruta «fuera_de_alcance» (confianza 0.98): El usuario pide la letra completa de una canción, lo cual está fuera del alcance del sistema.

## Caso 5 — turno `34595a13`

**Mensaje:** El servicio de identificación de canciones no está disponible, así que no puedo buscar canciones ahora. No invento una playlist sin el modelo: intenta más tarde.

1. **pedido** — Pedido: «Créame una playlist de 8 canciones sobre desamor»
2. **ruta** — Ruta «playlist» (confianza 1.00): El usuario solicita una playlist sobre un tema reconocible en las letras como es el desamor.
3. **plan** — Plan «Dolor y Olvido»: La ruptura (4), Superar (4)
4. **error** — Falló el servicio de predicción

## Caso 6 — turno `36e8e30c`

**Mensaje:** Armé «Luto en el corazon» con 8 canciones en 2 partes.

1. **pedido** — Pedido: «Hazme una playlist. de desamor»
2. **ruta** — Ruta «playlist» (confianza 1.00): El usuario solicita una playlist sobre un tema específico reconocible por las letras, que es el desamor.
3. **plan** — Plan «Luto en el corazon»: El Adios (4), La Soledad (4)
4. **herramienta** — identificar_por_letra: «llorar mentiras traicion olvidar recuerdos dolorosos» → 5 de 5 pasan
5. **herramienta** — identificar_por_letra: «mentiras tuyas destruyeron nuestro amor maldito» → 1 de 5 pasan
6. **herramienta** — identificar_por_letra: «sufrir desamor lagrimas tristes noches vacias» → 4 de 5 pasan
7. **herramienta** — identificar_por_letra: «olvidar besos falsos promesas rotas soledad» → 4 de 5 pasan
8. **verificacion** — Ronda 1: 13 de 14 encajan

| Sección | Canción | Artista | Palabras en común |
|---|---|---|---|
| El Adios | A la Ventaja | El Chulo | llorar, mentiras, traicion, dolorosos |
| El Adios | La Mia Vita | D.NADIE | llorar, mentiras, recuerdos, dolorosos |
| El Adios | Terapia | Silvito "El Libre" | llorar, traicion, olvidar, dolorosos |
| El Adios | Más Promesas | El Chulo | llorar, mentiras, dolorosos |
| La Soledad | Ojala | El Chulo | sufrir, noches, vacias |
| La Soledad | Sigo Siendo Yo | El Chulo | lagrimas, tristes |
| La Soledad | Pura Vida | Jacob Mey | sufrir, lagrimas |
| La Soledad | Como Pagarte | Yovanny Polanco | desamor, noches |
