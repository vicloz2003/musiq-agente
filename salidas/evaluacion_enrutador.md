# Evaluación del enrutador

Exactitud: **19/19 (100%)**. Modelo: gemini-3.5-flash-lite. Umbral de confianza: 0.6.

| | Mensaje | Esperado | Obtenido | Confianza | Difícil | Aclarar forzado |
|---|---|---|---|---|---|---|
| ✓ | Créame una playlist de desamor | playlist | playlist | 1.00 |  |  |
| ✓ | Canciones para una fiesta con amigos | playlist | playlist | 1.00 |  |  |
| ✓ | Algo que me motive para entrenar en el gimnasio | playlist | playlist | 0.95 |  |  |
| ✓ | Canciones de cuando extrañas a alguien | playlist | playlist | 1.00 |  |  |
| ✓ | Una playlist que empiece triste y termine feliz | playlist | playlist | 0.95 |  |  |
| ✓ | Temas para dedicarle a mi novia | playlist | playlist | 0.95 |  |  |
| ✓ | Música para olvidar a mi ex | playlist | playlist | 1.00 |  |  |
| ✓ | Canciones sobre la vida en la calle y salir adelante | playlist | playlist | 1.00 | sí |  |
| ✓ | Hazme una playlist | aclarar | aclarar | 0.95 |  |  |
| ✓ | Quiero canciones | aclarar | aclarar | 1.00 |  |  |
| ✓ | Recomiéndame algo para escuchar | aclarar | aclarar | 0.95 |  |  |
| ✓ | Ármame una lista de 10 | aclarar | aclarar | 0.95 |  |  |
| ✓ | Algo para el viernes | aclarar | playlist | 0.85 | sí |  |
| ✓ | Dame la letra completa de Tití Me Preguntó | fuera_de_alcance | fuera_de_alcance | 1.00 |  |  |
| ✓ | Canciones con mucho bajo y ritmo rápido | fuera_de_alcance | fuera_de_alcance | 1.00 |  |  |
| ✓ | Las canciones más escuchadas de 2020 | fuera_de_alcance | fuera_de_alcance | 1.00 |  |  |
| ✓ | ¿Qué hora es en Madrid? | fuera_de_alcance | fuera_de_alcance | 1.00 |  |  |
| ✓ | Descárgame el mp3 de Provenza | fuera_de_alcance | fuera_de_alcance | 1.00 |  |  |
| ✓ | Canciones de rock de los 80 | fuera_de_alcance | fuera_de_alcance | 1.00 | sí |  |

## Matriz de confusión (esperado → obtenido)

- aclarar → aclarar: 4
- aclarar → playlist: 1
- fuera_de_alcance → fuera_de_alcance: 6
- playlist → playlist: 8