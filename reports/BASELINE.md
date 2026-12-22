# Línea base 2018 a 2025

Generado el 2026-12-22T16:49:39+00:00. 2133 partidos de temporada regular (2018 a 2025, empates fuera). Datos en `reports/baseline_2018_2025.json`, gráfico en `reports/baseline_calibration.png`. Este documento lo genera `ensemblitz baseline`; no se edita a mano.

## Conclusiones en lenguaje llano

1. **El modelo propio, sin mirar el mercado, está por detrás de las casas.** Su log loss es 0,634 frente a 0,610 del cierre sin comisión: una diferencia de +0,0240 con intervalo del 95 % [+0,0166; +0,0316], que no incluye el cero. Acierta 64,7 % de los partidos frente al 66,4 % del mercado.
2. **El ensemble publicado casi copia al mercado y no lo mejora.** Log loss 0,611 contra 0,610 (+0,0014, IC 95 % en bloques de 2 semanas [−0,0001; +0,0029]): el punto estimado es peor que el mercado, pero la diferencia es mínima y sensible al tamaño de bloque (en Brier cruza cero en 1, 2 y 4 semanas, y en log loss cruza cero con bloques de 1 semana). Los pesos le dan al mercado de media un 74 % del total (88 % contando el LightGBM que corrige al mercado), así que no aporta información propia demostrable.
3. **Contra el spread, el modelo propio no llega al punto de equilibrio.** Apostando el lado que prefiere contra la línea de cierre: 1020-1061-52 (49,0 %, IC 95 % 46,9 % a 51,2 %). Para ganar dinero con una comisión típica hace falta un 52,38 %. Cuando el modelo discrepa 3 puntos o más del spread: 284-276-7 (50,7 %, IC 95 % 46,6 % a 54,8 %).
4. **La calibración no falla de forma grave.** La pendiente de calibración del ensemble es 0,99 (1 es perfecto) y en los favoritos del 75 % o más apenas está 0,7 puntos por encima de lo real. El modelo sin mercado es el que se pasa de confiado: 0,93 de pendiente. El tramo con mayor desviación del ensemble (con 100 partidos o más) es 65-70%: prevé 67,6 % y ocurre 62,0 % (284 partidos); con tan pocos partidos por tramo hay que leerlo con cautela.
5. **El extremizar existe, pero aquí no hace daño.** Los pesos del ensemble suman más de 1 en el 100 % de los reajustes (media 1,09). Con los pesos limitados a suma 1 el log loss baja 0,0006 y sin sesgo ni extremizar baja 0,0008, pero esa mejora no es estadísticamente distinguible de cero. No hay base para decir que las versiones restringidas calibren mejor fuera de muestra; tampoco para defender el extremizar.

## Reconciliación de población

- Filas regulares en alcance: 2141.
- Partidos jugados: 2141.
- Predicciones válidas para todas las fuentes: 2141.
- Empates excluidos: 8.
- Filas con predicciones ausentes: 0.
- Filas con probabilidades inválidas: 0.
- Muestra final puntuada: 2133.

Partidos excluidos y motivo:

- 2018_01_PIT_CLE (2018 semana 1): tie.
- 2018_02_MIN_GB (2018 semana 2): tie.
- 2019_01_DET_ARI (2019 semana 1): tie.
- 2020_03_CIN_PHI (2020 semana 3): tie.
- 2021_10_DET_PIT (2021 semana 10): tie.
- 2022_01_IND_HOU (2022 semana 1): tie.
- 2022_13_WAS_NYG (2022 semana 13): tie.
- 2025_04_GB_DAL (2025 semana 4): tie.

## Resultados globales

| Fuente | Acierto (IC 95 %) | Brier (IC 95 %) | Log loss (IC 95 %) | Pendiente calibración |
|---|---|---|---|---|
| Mercado (cierre sin comisión) | 66,4 % [64,5; 68,4] | 0,211 [0,204; 0,218] | 0,610 [0,594; 0,625] | 1,06 |
| Solo modelo (sin mercado) | 64,7 % [63,0; 66,3] | 0,221 [0,215; 0,228] | 0,634 [0,619; 0,648] | 0,93 |
| Ensemble publicado | 66,3 % [64,5; 68,2] | 0,212 [0,204; 0,219] | 0,611 [0,594; 0,627] | 0,99 |

Diferencia con el mercado (negativo = mejor que el mercado), bootstrap emparejado en bloques contiguos de 2 semanas estratificados por temporada (sin cruzar fronteras de temporada): 72 bloques en 8 temporadas, 10000 remuestreos, semilla 20260, IC percentil del 95 %.

| Fuente menos mercado | Δ log loss | IC 95 % | Δ Brier | IC 95 % |
|---|---|---|---|---|
| Solo modelo (sin mercado) | +0,0240 | [+0,0166; +0,0316] | +0,0103 | [+0,0069; +0,0137] |
| Ensemble publicado | +0,0014 | [−0,0001; +0,0029] | +0,0005 | [−0,0002; +0,0011] |
| Ensemble, pesos con suma ≤ 1 | +0,0008 | [−0,0003; +0,0019] | +0,0002 | [−0,0003; +0,0007] |
| Ensemble, suma = 1 y sin sesgo (sin extremizar) | +0,0006 | [−0,0004; +0,0015] | +0,0002 | [−0,0003; +0,0006] |

Sensibilidad al tamaño de bloque (estratificado por temporada):

| Esquema | Fuente menos mercado | Δ log loss | IC 95 % | Δ Brier | IC 95 % |
|---|---|---|---|---|---|
| 1 sem. (144 bloques) | Solo modelo (sin mercado) | +0,0240 | [+0,0167; +0,0314] | +0,0103 | [+0,0070; +0,0135] |
| 1 sem. (144 bloques) | Ensemble publicado | +0,0014 | [−0,0003; +0,0031] | +0,0005 | [−0,0002; +0,0012] |
| 2 sem. (72 bloques) | Solo modelo (sin mercado) | +0,0240 | [+0,0166; +0,0316] | +0,0103 | [+0,0069; +0,0137] |
| 2 sem. (72 bloques) | Ensemble publicado | +0,0014 | [−0,0001; +0,0029] | +0,0005 | [−0,0002; +0,0011] |
| 4 sem. (40 bloques) | Solo modelo (sin mercado) | +0,0240 | [+0,0175; +0,0309] | +0,0103 | [+0,0074; +0,0133] |
| 4 sem. (40 bloques) | Ensemble publicado | +0,0014 | [−0,0001; +0,0029] | +0,0005 | [−0,0001; +0,0011] |

## Por temporada

| Temporada | Partidos | Mercado (acierto / log loss) | Solo modelo | Ensemble | ATS solo modelo |
|---|---|---|---|---|---|
| 2018 | 258 | 66,3 % / 0,615 | 63,2 % / 0,633 | 65,5 % / 0,618 | 52,6 % |
| 2019 | 259 | 63,7 % / 0,619 | 63,7 % / 0,642 | 64,1 % / 0,623 | 47,8 % |
| 2020 | 261 | 67,8 % / 0,589 | 66,7 % / 0,617 | 67,0 % / 0,588 | 52,9 % |
| 2021 | 271 | 62,4 % / 0,622 | 63,5 % / 0,644 | 62,7 % / 0,623 | 50,9 % |
| 2022 | 269 | 65,8 % / 0,609 | 63,2 % / 0,638 | 66,5 % / 0,610 | 45,2 % |
| 2023 | 272 | 68,4 % / 0,627 | 64,3 % / 0,654 | 67,6 % / 0,628 | 46,1 % |
| 2024 | 272 | 71,3 % / 0,587 | 67,3 % / 0,606 | 72,1 % / 0,586 | 49,6 % |
| 2025 | 271 | 65,7 % / 0,609 | 65,3 % / 0,637 | 64,9 % / 0,611 | 47,0 % |

Con unos 270 partidos por temporada, una diferencia de 0,01 en log loss entre fuentes es ruido. Por eso lo que cuenta es el total y su intervalo.

## Calibración por deciles

Diez grupos de igual tamaño según la probabilidad prevista de victoria local. Gráfico: `reports/baseline_calibration.png`.

![Calibración](baseline_calibration.png)

**Mercado (cierre sin comisión)**

| Decil | Partidos | Prevista | Real | Real menos prevista |
|---|---|---|---|---|
| 1 | 214 | 22,5 % | 20,6 % | −1,9 pp |
| 2 | 214 | 33,2 % | 32,2 % | −1,0 pp |
| 3 | 214 | 40,3 % | 36,4 % | −3,8 pp |
| 4 | 213 | 46,9 % | 47,9 % | +0,9 pp |
| 5 | 213 | 54,5 % | 51,6 % | −2,8 pp |
| 6 | 213 | 59,6 % | 58,2 % | −1,4 pp |
| 7 | 213 | 64,2 % | 62,0 % | −2,2 pp |
| 8 | 213 | 69,8 % | 69,0 % | −0,8 pp |
| 9 | 213 | 75,6 % | 74,2 % | −1,4 pp |
| 10 | 213 | 83,8 % | 86,9 % | +3,1 pp |

**Solo modelo (sin mercado)**

| Decil | Partidos | Prevista | Real | Real menos prevista |
|---|---|---|---|---|
| 1 | 214 | 24,4 % | 30,8 % | +6,4 pp |
| 2 | 214 | 35,6 % | 32,7 % | −2,9 pp |
| 3 | 214 | 42,3 % | 36,0 % | −6,3 pp |
| 4 | 213 | 48,3 % | 46,0 % | −2,3 pp |
| 5 | 213 | 54,0 % | 51,6 % | −2,4 pp |
| 6 | 213 | 59,0 % | 58,7 % | −0,3 pp |
| 7 | 213 | 63,4 % | 60,6 % | −2,9 pp |
| 8 | 213 | 68,4 % | 69,0 % | +0,6 pp |
| 9 | 213 | 74,0 % | 70,4 % | −3,6 pp |
| 10 | 213 | 83,3 % | 83,1 % | −0,2 pp |

**Ensemble publicado**

| Decil | Partidos | Prevista | Real | Real menos prevista |
|---|---|---|---|---|
| 1 | 214 | 20,9 % | 21,0 % | +0,1 pp |
| 2 | 214 | 32,2 % | 33,2 % | +1,0 pp |
| 3 | 214 | 39,4 % | 35,5 % | −3,9 pp |
| 4 | 213 | 46,2 % | 48,4 % | +2,2 pp |
| 5 | 213 | 54,0 % | 51,2 % | −2,8 pp |
| 6 | 213 | 59,2 % | 58,7 % | −0,5 pp |
| 7 | 213 | 64,1 % | 62,4 % | −1,6 pp |
| 8 | 213 | 70,2 % | 64,8 % | −5,4 pp |
| 9 | 213 | 76,1 % | 78,9 % | +2,8 pp |
| 10 | 213 | 84,8 % | 85,0 % | +0,2 pp |

## Favoritos: ¿hay exceso de confianza?

Calibración del lado que cada fuente considera favorito, por tramos de su probabilidad. Los IC 95 % se calculan con bootstrap en bloques de 2 semanas estratificados por temporada (sin cruzar temporadas).

**Mercado (cierre sin comisión)**

| Tramo | Partidos | Prevista | Real | IC 95 % del real |
|---|---|---|---|---|
| 50-55% | 275 | 52,6 % | 48,7 % | 43,5 % a 53,9 % |
| 55-60% | 395 | 57,5 % | 60,3 % | 56,4 % a 64,1 % |
| 60-65% | 402 | 62,5 % | 58,5 % | 54,8 % a 62,2 % |
| 65-70% | 302 | 67,7 % | 66,6 % | 61,7 % a 71,7 % |
| 70-75% | 289 | 72,5 % | 75,1 % | 70,7 % a 79,5 % |
| 75-80% | 253 | 77,4 % | 79,4 % | 73,4 % a 85,2 % |
| 80%+ | 217 | 85,0 % | 85,7 % | 80,8 % a 90,3 % |

**Solo modelo (sin mercado)**

| Tramo | Partidos | Prevista | Real | IC 95 % del real |
|---|---|---|---|---|
| 50-55% | 355 | 52,5 % | 51,8 % | 46,8 % a 56,5 % |
| 55-60% | 420 | 57,5 % | 58,1 % | 54,1 % a 62,2 % |
| 60-65% | 398 | 62,6 % | 66,3 % | 62,0 % a 70,7 % |
| 65-70% | 301 | 67,6 % | 65,8 % | 61,1 % a 70,1 % |
| 70-75% | 266 | 72,3 % | 68,4 % | 63,1 % a 73,5 % |
| 75-80% | 185 | 77,2 % | 72,4 % | 66,1 % a 78,5 % |
| 80%+ | 208 | 84,2 % | 83,2 % | 78,4 % a 87,7 % |

**Ensemble publicado**

| Tramo | Partidos | Prevista | Real | IC 95 % del real |
|---|---|---|---|---|
| 50-55% | 280 | 52,8 % | 49,6 % | 44,1 % a 55,4 % |
| 55-60% | 370 | 57,5 % | 59,7 % | 55,1 % a 64,4 % |
| 60-65% | 389 | 62,4 % | 61,4 % | 57,4 % a 65,5 % |
| 65-70% | 284 | 67,6 % | 62,0 % | 56,7 % a 67,2 % |
| 70-75% | 287 | 72,3 % | 76,0 % | 70,6 % a 81,1 % |
| 75-80% | 257 | 77,4 % | 78,6 % | 73,1 % a 83,8 % |
| 80%+ | 266 | 85,2 % | 82,7 % | 78,2 % a 87,2 % |


### Cada fuente: sus favoritos al 75 % o más

| Fuente | N | Prevista | Real | Prevista menos real | IC 95 % de la brecha |
|---|---|---|---|---|---|
| Mercado (cierre sin comisión) | 470 | 80,9 % | 82,3 % | −1,41 pp | [−5,04; +2,26] pp |
| Solo modelo (sin mercado) | 393 | 80,9 % | 78,1 % | +2,79 pp | [−1,22; +6,78] pp |
| Ensemble publicado | 523 | 81,4 % | 80,7 % | +0,68 pp | [−2,72; +4,13] pp |

En los 523 partidos en que el ensemble da al favorito 75 % o más (mismos partidos para todas las fuentes): real 80,7 % (IC 95 % en bloques de 2 semanas 77,3 % a 84,0 %).

| Fuente | Prevista (media) | Prevista menos real | Log loss |
|---|---|---|---|
| Mercado (cierre sin comisión) | 80,1 % | −0,6 pp | 0,479 |
| Solo modelo (sin mercado) | 76,9 % | −3,8 pp | 0,507 |
| Ensemble publicado | 81,4 % | +0,7 pp | 0,482 |
| Ensemble, pesos con suma ≤ 1 | 79,7 % | −1,0 pp | 0,481 |
| Ensemble, suma = 1 y sin sesgo (sin extremizar) | 79,7 % | −1,0 pp | 0,480 |

Un valor positivo es exceso de confianza. El real queda dentro del intervalo de las previsiones del ensemble: no hay sobreconfianza demostrable en los favoritos claros.

## Pesos del apilado (colinealidad y extremizar)

Las entradas del apilado están muy correlacionadas (en log-odds): mercado con LightGBM sobre el mercado 0,96, mercado con Elo 0,85, Elo con Kalman 0,95. Con fuentes así, sumar señales (pesos con suma mayor que 1) empuja la probabilidad más allá de todas ellas.

Suma de pesos del ensemble por reajuste semanal: mínimo 1,03, media 1,09, máximo 1,24 (100 % de los reajustes por encima de 1). Solo modelo: media 1,07.

Coeficientes del primer reajuste de cada temporada (entrenado solo con temporadas anteriores). Orden: mercado, Elo, Kalman, LightGBM, LightGBM sobre el mercado, y sesgo.

| Temporada | Ensemble: pesos | Suma | Sesgo | Solo modelo: pesos (Elo, Kalman, LightGBM) | Suma |
|---|---|---|---|---|---|
| 2018 | 0,88, 0,27, 0,05, 0,00, 0,00 | 1,20 | −0,00 | 0,72, 0,29, 0,16 | 1,18 |
| 2019 | 0,85, 0,21, 0,06, 0,00, 0,00 | 1,12 | 0,03 | 0,55, 0,44, 0,16 | 1,14 |
| 2020 | 0,83, 0,19, 0,00, 0,00, 0,05 | 1,08 | −0,02 | 0,55, 0,28, 0,25 | 1,08 |
| 2021 | 0,80, 0,16, 0,00, 0,00, 0,16 | 1,12 | −0,06 | 0,55, 0,18, 0,37 | 1,09 |
| 2022 | 0,79, 0,09, 0,00, 0,00, 0,19 | 1,06 | −0,07 | 0,48, 0,09, 0,46 | 1,04 |
| 2023 | 0,81, 0,07, 0,00, 0,00, 0,20 | 1,07 | −0,05 | 0,46, 0,10, 0,47 | 1,04 |
| 2024 | 0,79, 0,01, 0,00, 0,00, 0,24 | 1,05 | −0,03 | 0,40, 0,13, 0,48 | 1,01 |
| 2025 | 0,79, 0,06, 0,00, 0,00, 0,24 | 1,09 | −0,04 | 0,43, 0,09, 0,52 | 1,04 |

Variantes restringidas, mismas pérdida y regularización (fuera de muestra, mismo walk-forward):

| Variante | Log loss | Brier | Pendiente | Δ log loss vs publicado | IC 95 % |
|---|---|---|---|---|---|
| Ensemble publicado | 0,611 | 0,212 | 0,99 | base | n/d |
| Ensemble, pesos con suma ≤ 1 | 0,610 | 0,211 | 1,08 | −0,0006 | [−0,0021; +0,0009] |
| Ensemble, suma = 1 y sin sesgo (sin extremizar) | 0,610 | 0,211 | 1,09 | −0,0008 | [−0,0023; +0,0006] |

**Veredicto.** Las variantes sin extremizar tienen log loss y Brier algo menores y corrigen el signo del exceso en favoritos, pero la mejora cabe dentro del ruido (el intervalo incluye el cero) y su pendiente de calibración se aleja de 1 por el otro lado (el mercado está ligeramente infraconfiado). Conclusión práctica: el extremizar no está estropeando la calibración, tampoco aporta. En la Fase 1 se evaluará la versión con suma de pesos igual a 1 como candidata, sin cambiar la producción ahora.

## ATS del modelo propio contra el cierre

| Muestra | G-P-E | % ganadas | IC 95 % | p-valor frente a 52,38 % |
|---|---|---|---|---|
| Todos los partidos | 1020-1061-52 | 49,0 % | 46,9 % a 51,2 % | 0,002 |
| Discrepa 3 puntos o más | 284-276-7 | 50,7 % | 46,6 % a 54,8 % | 0,446 |

ATS = apostar el lado que el modelo sin mercado prefiere contra el spread de cierre. El 52,38 % es el punto de equilibrio con cuota 1,91 (-110).

## Partes de lesiones de nflverse (para la Fase 1)

Pregunta: ¿el parte guarda el estatus que se conocía antes del partido o lo sobrescribe con los inactivos finales? Se ha comprobado con `scripts/audit_injuries.py` (temporada regular 2015 a 2025, cruzado con los snaps reales de cada jugador).

**Hallazgos**

1. **No se sobrescribe con los inactivos.** Hay una fila por jugador y semana, y conserva la etiqueta oficial `Questionable`, `Doubtful` y `Out`: 15463 filas `Questionable` y 66,7 % de ellas jugaron. Si se hubiera pisado con los inactivos del domingo, ese grupo estaría en 0 % o 100 %.
2. **Es el último parte oficial de la semana, no una foto de las 24 horas previas.** `date_modified` cae en viernes en el 80,0 % de las filas, en miércoles el 8,4 %, en sábado el 7,0 % y en jueves el 4,1 %. Las filas de miércoles son jugadores cuyo estatus no se volvió a tocar. Para 2025 la columna `date_modified` viene vacía, así que ahí no se puede reconstruir la hora.
3. **Las columnas útiles existen, pero el repositorio las tira.** nflverse trae `report_status` (etiqueta final), `practice_status` (entrenamiento del último día registrado), `report_primary_injury` y `date_modified`. `ensemblitz update` solo guardaba `report_status`; este PR hace que conserve también `practice_status` y `date_modified` (los datos tienen que volver a descargarse con `ensemblitz update`).
4. **Solo hay una versión por jugador y semana.** Si un jugador pasó de `Questionable` a `Out` el sábado, el miércoles anterior ya no se ve. Para una prueba con el parte del viernes hay que aceptar que `report_status` es el último antes del partido (jueves a sábado) y documentarlo; una foto exacta de 24 horas antes no existe en esta fuente.

**Probabilidad real de jugar según la etiqueta** (jugó = aparece con algún snap)

| Etiqueta del parte | Filas | Jugó |
|---|---|---|
| Out | 11041 | 0,1 % |
| Doubtful | 1870 | 0,9 % |
| Questionable | 15463 | 66,7 % |
| Probable | 2553 | 95,4 % |
| (sin etiqueta) | 27516 | 92,9 % |

`Questionable` según el entrenamiento registrado:

| Entrenamiento | Filas | Jugó |
|---|---|---|
| Completo | 3083 | 79,7 % |
| Limitado | 9742 | 68,5 % |
| No entrenó | 2469 | 43,5 % |

Por posición hay diferencias grandes: un QB `Questionable` juega el 45,7 % de las veces (339 casos) y un CB el 59,5 %, frente al 71,2 % de un LB.

**Qué significa para la Fase 1.** La baja no se puede tratar como 0 o 1. Se usará la probabilidad de jugar medida arriba (por etiqueta, posición y entrenamiento) multiplicada por el impacto del jugador en puntos de spread. El experimento es reproducible porque el estatus del parte es lo que se sabía antes del partido, pero cualquier cifra de rendimiento del jugador debe calcularse solo con semanas anteriores. Detalle completo en `reports/injury_audit.json`.

## Protocolo y límites

- Strict walk-forward stacking. Every fold is fitted before each (season, week) using earlier weeks only. Primary uncertainty uses a paired 2-week block bootstrap stratified by season (never crossing season boundaries), with 1-week and 4-week sensitivity checks. Ties and invalid/missing probabilities are excluded and reconciled in population.
- El audit recalcula los apilados desde las predicciones fuera de muestra de los componentes (`reports/baseline_components.parquet`). Que esos componentes sean honestos lo cubren los tests de fugas del pipeline; `python scripts/check_baseline.py --full` los regenera desde los datos de nflverse.
- Los modelos usan el spread y la moneyline de cierre de nflverse; el mercado de cierre es el rival más duro posible y no se puede apostar a esa cuota en España.
- El intervalo de confianza no corrige que se miren varias fuentes y variantes a la vez.
- Esta línea base queda fija. La barrera de CI (`scripts/check_baseline.py`) falla si el log loss de cualquiera de las dos fuentes sube más de 0,0015 o el Brier más de 0,0007.
