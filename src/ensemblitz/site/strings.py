"""Every user-facing string of the site, in Spanish (default) and English.

Both tables must have exactly the same keys (tests/test_site.py checks it, and that every key
used by a template exists). ``{name}`` marks a placeholder. Spanish uses comma decimals, a narrow
no-break space before ``%`` and no em dashes (the project's anti-slop rules); English uses dots.
Team names are the official English ones in both languages.
"""

from __future__ import annotations

PC = "\u202f%"  # narrow no-break space and percent sign, Spanish style

ES: dict[str, str] = {
    "na": "n/d",
    "even": "igualado",
    "tie": "empate",
    "night_thu": "jueves noche en EE.\u202fUU.",
    "night_mon": "lunes noche en EE.\u202fUU.",
    "night_sun": "domingo noche en EE.\u202fUU.",
    "status_out": "Baja",
    "status_doubtful": "Muy dudoso",
    "status_questionable": "Dudoso",
    "status_returning": "Vuelve",
    "status_other": "Novedad",
    "site.title": "Pronósticos NFL",
    "site.description": (
        "Quién gana cada partido de la NFL, por cuánto y cuántos puntos se esperan, con la "
        "predicción de un modelo propio contrastada con el mercado. Picks guardados antes del saque."
    ),
    # navigation and chrome
    "nav.skip": "Saltar al contenido",
    "nav.home_aria": "ensemblitz, inicio",
    "nav.aria": "Secciones",
    "nav.week": "Jornada",
    "nav.history": "Historial",
    "nav.method": "Método",
    "nav.verify": "Verificar",
    "nav.code": "Código",
    "nav.data_of": "Datos del {when}",
    "nav.lang_aria": "Read this page in English",
    "nav.theme_aria": "Cambiar entre tema claro y oscuro",
    "foot.generated": "Últimos picks guardados el {when}. Se guardan antes del saque y no se editan.",
    "foot.license": "Licencia MIT. Datos de nflverse bajo licencia CC-BY 4.0. Tipografías IBM Plex Sans y Paper Mono con licencia SIL OFL.",
    # week page
    "week.title": "Jornada {week}",
    "week.h1": "Jornada {week}",
    "week.lede": (
        "Temporada NFL {season}: probabilidades, puntos esperados y márgenes de un modelo "
        "estadístico propio que no usa las cuotas, guardados antes del saque. Comparamos cada "
        "lectura con el mercado como referencia; horas de Madrid."
    ),
    "week.read_aria": "Resumen de la jornada",
    "week.read_games": "partidos en la jornada",
    "week.read_flags": "partidos donde diferimos del mercado",
    "week.read_next": "{away} en {home}",
    "week.read_next_live": "hasta {away} en {home}",
    "week.read_hits": "picks acertados",
    "week.nav": "Jornadas",
    "week.nav_aria": "Jornadas",
    "week.nav_item": "Jornada {w}",
    "week.legend": (
        "Puntos esperados por equipo y, entre paréntesis, el rango que cubre el 80\u202f% de los "
        "resultados simulados."
    ),
    "week.legend_flag": "Filete cobalto: nuestra probabilidad se separa {n} puntos o más de la del mercado (desacuerdo entre lecturas, no ventaja).",
    "week.legacy": (
        "Algunos partidos de esta jornada se guardaron antes del cambio de modelo y muestran el "
        "pick de entonces, que mezclaba modelo y mercado. Se indica en cada uno."
    ),
    "filter.label": "Filtrar partidos",
    "filter.all": "Todos",
    "filter.flags": "Donde diferimos del mercado",
    "filter.team": "Mi equipo",
    "filter.empty": "Ningún partido coincide con los filtros activos.",
    "team.label": "Seguir equipo",
    "team.none": "Ninguno",
    "cols.time": "Hora",
    "cols.game": "Partido",
    "cols.win": "Gana",
    "cols.points": "Puntos esperados",
    "cols.margin": "Margen",
    "cols.total": "Total",
    "day.games_one": "{n} partido",
    "day.games_n": "{n} partidos",
    "day.night": "{night}",
    "notes.aria": "Notas",
    "notes.saved": "Picks guardados el {when}.",
    "notes.market_books": (
        "«Mercado» en esta página es el consenso previo al partido (The Odds API, sin margen). "
        "El historial usa otra referencia: la línea guardada con cada pick."
    ),
    "notes.market_nflverse": (
        "«Mercado» en esta página es la línea previa al partido de nflverse, sin margen, porque "
        "esta jornada no tiene consenso previo al partido. El historial usa la línea guardada "
        "con cada pick."
    ),
    "notes.method": "Cómo lo medimos.",
    "notes.disclaimer": "Es un ejercicio de estadística, no una recomendación de apuesta.",
    # card
    "card.at": "en",
    "card.wins": "Gana {team}",
    "card.win_aria": "{team} gana con una probabilidad del {p}",
    "card.market": "Mercado: {p} (nosotros {d})",
    "card.market_flagged": "Mercado: {p}",
    "card.final": "Final: {away} {a}, {home} {h}.",
    "card.hit": "Pick acertado.",
    "card.miss": "Pick fallado.",
    "card.hit_short": "Acierto",
    "card.miss_short": "Fallo",
    "card.absences": "Bajas notables: {list}.",
    "card.absence_item": "{player} ({team}, {status}, {pts} pts)",
    "card.absences_note": "Contexto: no está incluido en el número.",
    "card.band_happened": "Esto pasó.",
    "card.band_outside": "El resultado quedó fuera de estos tres.",
    "band.away_22p": "{team} por 22 o más",
    "band.away_15_21": "{team} por 15 a 21",
    "band.away_15": "{team} por 15 o más",
    "band.away_8_14": "{team} por 8 a 14",
    "band.away_4_7": "{team} por 4 a 7",
    "band.away_1_7": "{team} por 1 a 7",
    "band.away_1_3": "{team} por 1 a 3",
    "band.tie": "Empate",
    "band.home_1_3": "{team} por 1 a 3",
    "band.home_1_7": "{team} por 1 a 7",
    "band.home_4_7": "{team} por 4 a 7",
    "band.home_8_14": "{team} por 8 a 14",
    "band.home_15_21": "{team} por 15 a 21",
    "band.home_15": "{team} por 15 o más",
    "band.home_22p": "{team} por 22 o más",
    "game.bands_h": "Márgenes más probables",
    "game.bands_note": "Los tres márgenes con más peso en la simulación del marcador. Un empate es su propia banda.",
    # news
    "news.title": "Última hora",
    "news.note": "Contexto: no se aplica a las cifras de la predicción.",
    "news.source": "fuente",
    # game page
    "game.description": "{away} en {home}: gana {fav} con un {p}. Puntos esperados, margen, total y contexto.",
    "game.week_ctx": "Jornada {week}, temporada {season}.",
    "game.tz_note": "(hora de Madrid)",
    "game.read_aria": "Resumen del partido",
    "game.margin_of": "margen, {txt}",
    "game.total_label": "puntos en total",
    "game.market_label": "probabilidad del mercado",
    "game.legacy": (
        "Este partido se guardó antes del cambio de modelo: su pick mezclaba modelo y mercado y "
        "no tiene rangos por equipo."
    ),
    "game.points_h": "Puntos esperados",
    "game.col_team": "Equipo",
    "game.col_exp": "Esperados",
    "game.col_range": "Rango del 80\u202f%",
    "game.row_margin": "Margen",
    "game.row_total": "Total",
    "game.margin_range": "{lo} a {hi}",
    "game.range_note": (
        "El rango deja fuera el 10\u202f% de los resultados simulados más bajos y el 10\u202f% de los más altos."
    ),
    "game.example": (
        "Un marcador de ejemplo: {away} {a}, {home} {h}. Es uno entre muchos posibles y ninguno "
        "llega al 2\u202f% de probabilidad."
    ),
    "game.market_h": "Frente al mercado",
    "game.ours": "Nuestro modelo",
    "game.market": "Mercado",
    "game.diff": "Diferencia",
    "game.market_src_label": "Fuente",
    "game.market_src_odds_api": "Consenso The Odds API ({n} operadores, sin margen)",
    "game.market_src_nflverse_pre": "Línea pre-partido de nflverse (sin margen)",
    "game.market_src_nflverse_close": "Línea histórica de nflverse (sin margen)",
    "game.market_time_fetched": "Descargado el {when} (caché de The Odds API).",
    "game.market_time_captured": "Capturado el {when} (instantánea de cuotas).",
    "game.market_time_read": "Leído el {when} (al generar la predicción).",
    "game.ref_line_h": "Línea de referencia (nflverse)",
    "game.line": "Spread y total",
    "game.line_total": "total {v}",
    "game.ref_line_note": "Datos del calendario pre-partido de nflverse; fuente distinta al consenso de probabilidad de The Odds API.",
    "game.market_src_books": "El mercado es el consenso de {n} operadores (The Odds API), sin su margen.",
    "game.market_src_nflverse": "El mercado es la línea pre-partido de nflverse, sin su margen.",
    "game.market_note": "Es solo una referencia: no usamos sus cifras para calcular las nuestras.",
    "game.flag_text": (
        "El modelo da a {fav} un {ours} y el mercado un {mkt}: {d} puntos de diferencia. En "
        "2018-2025, con brechas de {n} puntos o más ({n_games} de {n_total} partidos), el modelo "
        "acertó un {model_acc} (IC 95\u202f%: {model_lo} a {model_hi}) frente al {market_acc} del "
        "mercado histórico ({market_lo} a {market_hi}). Esta marca indica desacuerdo entre "
        "lecturas, no una ventaja."
    ),
    "week.gap_warn": "Discrepancia fuerte con el mercado: {n} puntos o más",
    "game.gap_h": "Dónde discrepamos fuerte con el mercado: {n} puntos o más",
    "game.gap_stats_aria": "Acierto histórico con una discrepancia de {n} puntos o más",
    "game.gap_model": "Solo el modelo",
    "game.gap_market": "Mercado",
    "game.gap_ci": "IC 95\u202f%: {lo} a {hi}",
    "game.gap_body": (
        "En {n_games} de {n_total} partidos decididos de 2018-2025 ({share}) la brecha fue de {n} "
        "puntos o más. En esos partidos el mercado acertó un {market_acc} y el modelo solo un "
        "{model_acc}: {gap} puntos de diferencia (IC 95\u202f%: {gap_lo} a {gap_hi}, bloques de "
        "2 semanas)."
    ),
    "game.gap_caveat": (
        "La brecha puede reflejar factores que el modelo no recoge. No es una señal de valor ni "
        "una recomendación de apuesta."
    ),
    "game.close_text": "El modelo da a {fav} un {ours} y el mercado un {mkt}: lecturas parecidas.",
    "game.context_h": "Contexto",
    "game.absences_h": "Bajas notables",
    "game.absence": "{player} ({team}): {status}. Valor aproximado: {pts} puntos de margen por partido.",
    "game.absences_note": (
        "Es contexto y no entra en las cifras de arriba. Los puntos son una estimación del valor "
        "del jugador sobre su reemplazo. En las pruebas de 2018 a 2025, ajustar el número por "
        "lesiones no mejoró la predicción de forma significativa."
    ),
    "game.dist_h": "Cuánto puede variar",
    "game.chart_margin": "Margen simulado (local menos visitante)",
    "game.chart_total": "Total de puntos simulado",
    "game.dist_note": "Cada barra es la frecuencia de un resultado entre miles de partidos simulados.",
    "game.tech_h": "Detalle técnico",
    "game.tech_src": "Fuente",
    "game.tech_prob": "Probabilidad de {team}",
    "game.tech_note": "Los tres primeros modelos forman el número del titular. LightGBM sobre el mercado y la mezcla usan la referencia pre-partido de nflverse como entrada.",
    "game.back": "Volver a la jornada {week}",
    "game.copy_link": "Copiar enlace",
    "game.copied": "Enlace copiado",
    "game.copy_fail": "No se pudo copiar el enlace",
    "fact.rest": "Descanso",
    "fact.rest_v": "{home} {h} días, {away} {a} días",
    "fact.trip": "Viaje del visitante",
    "fact.trip_v": "{away}, {km} km",
    "fact.qb": "QB titular",
    "fact.qb_change": "cambio de titular en {teams}",
    "fact.qb_same": "sin cambios respecto al último partido",
    "fact.venue": "Estadio",
    "fact.venue_dome": "Cubierto o con techo cerrado",
    "fact.venue_open": "Aire libre, {temp}, viento {wind}",
    "fact.venue_open_nowx": "Aire libre. El tiempo previsto todavía no entra en el modelo",
    "pit.h": "Capturas previas al saque",
    "pit.captured": "Capturado el {when}.",
    "pit.movement_h": "Cambios capturados antes del saque",
    "pit.qb": "QB previsto",
    "pit.qb_v": "{away}: {away_qb}; {home}: {home_qb}",
    "pit.wx": "Tiempo previsto",
    "pit.wx_v": "{temp}, viento {wind}, rachas {gust}, probabilidad de lluvia {prob}, {precip} mm.",
    "pit.roof_dome": "Estadio cubierto.",
    "pit.roof_closed": "Techo cerrado.",
    "pit.roof_open": "Techo abierto.",
    "pit.roof_outdoors": "Aire libre.",
    "pit.changed": "cambio respecto a la captura anterior",
    "pit.note": "Estas capturas son contexto y no entran en el número del modelo.",
    "pit.credit_qb": "QB previsto según el depth chart de nflverse.",
    "pit.credit_wx": (
        'Pronóstico de <a href="https://open-meteo.com/" rel="noopener">Open-Meteo</a>, '
        'licencia <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener">'
        "CC BY 4.0</a>. Las unidades se convierten para mostrarlas (°C, km/h)."
    ),
    "chart.line": "nflverse {v}",
    "chart.wins": "gana {team}",
    "chart.points": "puntos totales",
    "chart.margin_aria": "Distribución del margen simulado (local menos visitante)",
    "chart.total_aria": "Distribución del total de puntos simulado",
    # the one-sentence reason
    "why_qb": "Lo que más pesa: {team} cambia de quarterback titular respecto a su último partido.",
    "why_rest": "Lo que más pesa: {team} llega con {n} días de descanso y su rival con {m}.",
    "why_trip": "Lo que más pesa: {team} viaja {km} km para visitar a {home}.",
    "why_wind": "Lo que más pesa: viento de {wind}, que resta juego aéreo.",
    "why_home": "Partido parejo: la ventaja de jugar en casa inclina el pick hacia {team}.",
    "why_away_close": "Partido parejo: {team} es algo mejor, incluso jugando fuera.",
    "why_form": "Lo que más pesa: la forma reciente. El modelo ve a {team} claramente por encima de {other}.",
    "why_v1": (
        "Duelo más marcado: ataque de {unit} de {off} (#{off_rank}) frente a defensa de {unit} "
        "de {dfn} (#{def_rank}). El mayor peso del margen en el modelo procede de {comp}."
    ),
    "why_v1_qb": (
        "Cambio de QB titular en {qb_teams}. Duelo más marcado: ataque de {unit} de {off} "
        "(#{off_rank}) frente a defensa de {unit} de {dfn} (#{def_rank}); mayor peso del margen "
        "en {comp}."
    ),
    "unit_pass": "pase",
    "unit_rush": "carrera",
    "comp_short_elo": "Elo",
    "comp_short_kf": "Kalman",
    "comp_short_lgbm": "LightGBM",
    "game.matchups_h": "Duelos a vigilar",
    "game.m_col_unit": "Duelo",
    "game.m_col_off": "Ataque (EPA/jug.)",
    "game.m_col_def": "Defensa permitida",
    "game.m_row": "{unit}: {off} vs {dfn}",
    "game.m_rank_val": "#{rank} ({val})",
    "game.m_note": (
        "EPA por jugada ajustada por rival en ataque (más alto = mejor) y EPA permitida por "
        "jugada en defensa (más bajo = mejor), con rankings pre-partido 1 a 32 (empates por "
        "orden alfabético). La ventaja del cara a cara suma los dos valores impresos: es una "
        "lectura descriptiva, no un efecto causal ni una predicción de margen."
    ),
    "game.m_early_h": "Inicio de temporada",
    "game.m_early_note": (
        "Inicio de temporada (jornada {week}): los ratings pre-partido combinan pocos partidos "
        "recientes con encogimiento fuerte hacia la media de la liga."
    ),
    "game.qb_h": "Quarterbacks (EPA por dropback)",
    "game.qb_row": "{team}",
    "game.qb_val": "{epa} EPA/dropback ({db} dropbacks efectivos)",
    "game.qb_note": (
        "Media ponderada con decaimiento temporal de EPA por dropback del titular previsto "
        "(datos pre-partido de nflverse, sin ajuste por rival)."
    ),
    "mu.h": "Cara a cara",
    "mu.block": "Ataque de {off} contra defensa de {dfn}",
    "mu.col_metric": "Métrica",
    "mu.col_off": "Ataque de {team}",
    "mu.col_def": "Defensa de {team}",
    "mu.col_edge": "Ventaja",
    "mu.m_pass": "EPA por jugada de pase (def.: permitida)",
    "mu.m_rush": "EPA por jugada de carrera (def.: permitida)",
    "mu.m_sr": "Tasa de éxito (def.: permitida)",
    "mu.m_rating": "Rating Kalman en puntos (def.: permitidos)",
    "mu.val_games": "{v} (n={n} partidos)",
    "mu.val_db": "{v} (n={n} dropbacks)",
    "mu.edge_val": "{team} +{v}",
    "mu.even": "igualado",
    "mu.qb_h": "Quarterback titular: EPA por dropback",
    "mu.qb_col_team": "{team} (visitante)",
    "mu.qb_col_team_home": "{team} (local)",
    "mu.qb_edge_label": "Ventaja",
    "mu.note": (
        "Solo datos de jornadas anteriores a la {week}, de nflverse. El EPA de pase y de carrera, "
        "y la tasa de éxito cuando esté, ya vienen encogidos con DecayedMean hacia la media de la "
        "liga (0); k = {kp} jugadas de pase, {kr} de carrera, {ks} de tasa de éxito y {kq} dropbacks "
        "de QB (jugadas/dropbacks, no partidos). Los ratings de ataque y defensa son del filtro "
        "Kalman, no de DecayedMean."
    ),
    "mu.note_n": (
        "El n de equipo son partidos ya jugados en {season} (los pesos efectivos por jugada no "
        "están en el snapshot); el n de QB son dropbacks efectivos con decaimiento. La ventaja "
        "suma los dos valores mostrados."
    ),
    "mu.sr_gap": "La tasa de éxito aún no se guarda en el pick congelado, por eso la fila no aparece (n/d).",
    "mu.unavailable": "Este pick no guardó datos pre-partido para el cara a cara.",
    "mu.epa_cue": "Las barras de EPA parten de 0,00 (media NFL). A la derecha (+) favorece al ataque; a la izquierda (−) favorece a la defensa (en defensa permitida, un valor negativo es mejor).",
    "mu.calc_h": "Detalle del cálculo",
    "mu2.h": "Tasas de jornadas anteriores",
    "mu2.lede": (
        "Cifras descriptivas de las jornadas 1 a {through} de esta temporada, "
        "anteriores a la {week}. El ataque muestra lo que produjo o sufrió; "
        "la defensa, lo que generó o permitió."
    ),
    "mu2.disclaimer": (
        "Estas tasas son contexto histórico. "
        "<strong>No entran en la probabilidad de victoria ni en el margen del modelo.</strong>"
    ),
    "mu2.col_off": "Ataque {team}",
    "mu2.col_def": "Def. {team}",
    "mu2.m_sack": "Tasa de sack (ataque: sufrida; defensa: generada)",
    "mu2.m_qb_hit": "Tasa de golpe al QB (ataque: sufrida; defensa: generada)",
    "mu2.m_explosive": "Tasa de jugada explosiva (pase de 20+ yardas o carrera de 10+)",
    "mu2.m_third": "Conversión de tercer down",
    "mu2.m_rz_td": "Touchdown en viaje a zona roja",
    "mu2.league_avg": "Media liga",
    "mu2.scale_note": "Cada fila va de 0 al mayor valor entre su mínimo fijo y el máximo mostrado; la marca vertical es la media de la liga con partidos previos.",
    "mu2.pace_h": "Ritmo",
    "mu2.m_pace": "Jugadas de scrimmage por partido",
    "mu2.m_neutral": "Jugadas neutrales por partido",
    "mu2.n_games": "Partidos previos usados",
    "mu2.how_h": "Cómo leer estas tasas",
    "mu2.how_body": (
        "Sack y golpe al QB se miden sobre dropbacks. Una jugada explosiva es un pase de "
        "20 yardas o más, o una carrera de 10 o más. El tercer down usa las conversiones "
        "marcadas en el play-by-play. La zona roja cuenta viajes que llegan a la yarda 20 "
        "rival y terminan en touchdown. El ritmo neutral usa jugadas de scrimmage con "
        "probabilidad de victoria entre 0,20 y 0,80 en los tres primeros cuartos. "
        "En sack y golpe al QB, un valor más bajo en ataque (sufridos) y más bajo en defensa "
        "(generados) favorece al ataque. En jugada explosiva, conversión de tercer down y "
        "touchdown en zona roja, un valor más alto en ataque (producido) y más alto en "
        "defensa (permitido) favorece al ataque."
    ),
    "mu2.credit": (
        'Datos de <a href="https://github.com/nflverse" rel="noopener">nflverse</a> '
        "agregados por equipo y jornada para calcular tasas históricas descriptivas, "
        'licencia <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener">'
        "CC BY 4.0</a>. Solo se usan jornadas completadas anteriores."
    ),
    "game.absences_cutoff": (
        "Diagnóstico de contexto de nflverse (corte {when}); no entra en ninguna probabilidad ni margen."
    ),
    "game.tech_stack_h": "Agregación exacta del titular (stack sin mercado)",
    "game.tech_stack_col_pw": "Peso logit",
    "game.tech_stack_col_lc": "Aporte logit",
    "game.tech_stack_col_mw": "Peso margen",
    "game.tech_stack_col_mc": "Aporte margen",
    "game.tech_stack_bias": "Sesgo logit (Platt)",
    "game.tech_stack_note": (
        "Probabilidad del titular = sigmoide(suma de aportes logit + sesgo). Margen del titular = "
        "suma de aportes de margen (local menos visitante)."
    ),
    "game.tech_lgbm_h": "Atribuciones TreeSHAP de LightGBM (solo componente LightGBM)",
    "game.tech_lgbm_col_grp": "Grupo de variables",
    "game.tech_lgbm_col_val": "Aporte al margen de LightGBM",
    "game.tech_lgbm_base": "Valor base de LightGBM",
    "game.tech_lgbm_pred": "Margen predicho por LightGBM",
    "game.tech_lgbm_note": (
        "Descomposición exacta TreeSHAP del componente LightGBM sin mercado (local menos visitante). "
        "No explica el stack completo ni redistribuye pesos de Kalman o Elo."
    ),
    "grp_pass_game": "Juego aéreo (EPA pase)",
    "grp_rush_game": "Juego terrestre (EPA carrera)",
    "grp_efficiency": "Tasa de éxito",
    "grp_qb": "Quarterback (EPA/dropback y cambios)",
    "grp_team_strength": "Fuerza global previa (Kalman y Elo)",
    "grp_situational": "Situacional (descanso, viaje, campo, clima)",
    "game.tech_kf_h": "Descomposición exacta de Kalman (solo componente Kalman)",
    "game.tech_kf_hfa": "Factor campo de Kalman",
    "game.tech_kf_h_vs_a": "Ataque {home} + defensa permitida {away}",
    "game.tech_kf_a_vs_h": "Menos (ataque {away} + defensa permitida {home})",
    "game.tech_kf_total": "Margen de Kalman (local menos visitante)",
    "game.tech_elo_h": "Descomposición exacta de Elo (solo componente Elo)",
    "game.tech_elo_team": "Diferencial de rating ({home} {hr} vs {away} {ar})",
    "game.tech_elo_hfa": "Factor campo de Elo",
    "game.tech_elo_total": "Margen de Elo (local menos visitante)",
    # model components
    "comp_ensemble_model_only": "Modelo solo (sin mercado)",
    "comp_elo": "Elo con margen de victoria",
    "comp_kf": "Kalman (fuerza dinámica)",
    "comp_lgbm": "LightGBM sin mercado",
    "comp_market": "Mercado (cierre histórico, sin margen)",
    "comp_lgbm_mkt": "LightGBM sobre el mercado",
    "comp_ensemble": "Modelo mezclado con el mercado",
    "model_market": "Mercado (cierre)",
    "model_elo": "Elo (margen de victoria)",
    "model_kf": "Kalman (fuerza dinámica)",
    "model_lgbm": "LightGBM (sin mercado)",
    "model_lgbm_mkt": "LightGBM (residuo frente al mercado)",
    "model_sim": "Simulador (parámetros Kalman)",
    "model_ens": "Modelo mezclado con el mercado",
    # history
    "hist.title": "Historial",
    "hist.lede": "Picks guardados antes del saque: qué dijimos antes de cada partido y qué pasó, sin cambiar nada después.",
    "hist.read_aria": "Resumen del historial",
    "hist.read_hits": "picks acertados",
    "hist.read_pct": "de acierto",
    "hist.rule_h": "Cómo se guarda",
    "hist.rule_1": (
        "Cada pick se guarda en el repositorio antes del saque y no se edita. Solo se califican "
        "los partidos con pick guardado antes de empezar."
    ),
    "hist.rule_2": (
        "Desde la jornada 11 de 2026 el pick oficial es el del modelo solo, sin mezclar con el "
        "mercado. Los picks guardados antes de un cambio se quedan como estaban y se marcan en la "
        "tabla."
    ),
    "hist.rule_3": (
        "El modelo solo, la mezcla con el mercado y el mercado se califican sobre los mismos "
        "partidos, para comparar sin sesgo."
    ),
    "hist.rule_4": (
        "Las jornadas 11 y 12 se publicaron el 17 de noviembre con la mezcla y se volvieron a "
        "guardar el 18 de noviembre con el modelo solo, antes de que se jugara ningún partido."
    ),
    "hist.results_h": "Resultados",
    "hist.col_source": "Fuente",
    "hist.col_hits": "Aciertos",
    "hist.col_pct": "Acierto",
    "hist.src_official": "Pick oficial (el titular de cada fecha)",
    "hist.src_model_only": "Modelo solo, sin mercado",
    "hist.src_ensemble": "Modelo mezclado con el mercado",
    "hist.src_market": "Mercado (al predecir)",
    "hist.kind_model_only": "modelo solo",
    "hist.kind_ensemble": "mezcla con el mercado (anterior)",
    "hist.chart_aria": "Acierto acumulado del pick oficial y del mercado",
    "hist.series_official": "Pick oficial",
    "hist.series_market": "Mercado",
    "hist.chart_note": "Porcentaje de aciertos acumulado, partido a partido. Con pocos partidos la línea salta mucho.",
    "hist.games_h": "Partido a partido",
    "hist.col_date": "Fecha",
    "hist.col_game": "Partido",
    "hist.col_pick": "Pick",
    "hist.col_p": "Probabilidad",
    "hist.col_final": "Final",
    "hist.col_ok": "Resultado",
    "hist.col_kind": "Tipo de pick",
    "hist.empty": "Todavía no hay partidos terminados con pick guardado. Aquí aparecerán el día después de cada partido.",
    "hist.saved_h": "Picks guardados",
    "hist.saved_lede": (
        "Cada jornada. «Primer guardado» es la publicación más antigua anterior al primer saque. "
        "«Calificación» es el momento del archivo de resultados, y no es la hora del pick."
    ),
    "hist.col_week": "Jornada",
    "hist.col_saved": "Primer guardado",
    "hist.col_first": "Primer saque",
    "hist.col_n": "Partidos",
    "hist.col_headline": "Número principal",
    "hist.week_n": "Jornada {week}, {season}",
    "hist.official_h": "Registro oficial 2026",
    "hist.scope": "Solo cuentan los picks guardados antes del saque y calificados contra el resultado real de 2026. Los backtests de 2018 a 2025 no entran en ninguna cifra de esta página.",
    "hist.cov_note": "El mercado cubrió {m} de {n} partidos. Su acierto se calcula sobre esos {m}, no sobre los {n}.",
    "hist.market_note": (
        "El mercado de este registro es la línea de nflverse guardada con el pick, antes del "
        "partido. No es el consenso previo al partido de la página de la jornada. Son fuentes "
        "distintas; que no coincidan no es un error de datos."
    ),
    "hist.weekly_h": "Resumen por jornada",
    "hist.w_games": "Partidos",
    "hist.w_acc": "Acierto del modelo",
    "hist.w_ll": "Log loss del modelo solo",
    "hist.w_mll": "Log loss del mercado",
    "hist.w_gap": "Diferencia de log loss",
    "hist.w_band": "Banda en el top 3",
    "hist.w_total": "Total 2026",
    "hist.w_with_mkt": "{n} ({m} con mercado)",
    "hist.w_band_v": "{hits}/{n} ({pct}; n = {n})",
    "hist.weekly_note": "Log loss menor es mejor. El modelo solo y el mercado se comparan sobre los mismos partidos; una diferencia negativa significa que el modelo midió mejor. Los picks guardados antes de que existieran las bandas de margen muestran n/d.",
    "hist.band_note": "La tasa top-3 de bandas se calcula sobre n = {n} partidos con banda disponible, no sobre el total de picks oficiales.",
    "hist.cal_h": "Fiabilidad de las probabilidades",
    "hist.cal_lede": "Cada partido calificado cae en un tramo según la probabilidad que dio el modelo a su pick. Se compara esa probabilidad con la frecuencia con la que el pick ganó.",
    "hist.cal_aria": "Probabilidad prevista y frecuencia observada por tramo",
    "hist.cal_bin": "Probabilidad del pick",
    "hist.cal_n": "Partidos",
    "hist.cal_pred": "Prevista",
    "hist.cal_obs": "Observada",
    "hist.cal_bars": "Prevista (línea) y observada (barra)",
    "hist.cal_bin_v": "{lo} a {hi} %",
    "hist.cal_small": "Pocos partidos",
    "hist.cal_caveat": "Muestra pequeña: {n} partidos calificados en total y hasta {top} en el tramo más lleno. Un tramo con menos de {min} partidos no permite sacar conclusiones; las diferencias de esta tabla son ruido hasta que crezca la muestra.",
    "hist.ledger_h": "Registro completo de picks",
    "hist.ledger_lede": (
        "Cada partido calificado de 2026. «Primer guardado» es la publicación más antigua del "
        "pick anterior al saque. «Calificación» es el momento en que se escribió el resultado "
        "y no sustituye a esa hora. El mercado es la probabilidad de la línea guardada con el "
        "pick, sobre el mismo equipo."
    ),
    "hist.col_frozen": "Primer guardado (UTC)",
    "hist.col_graded": "Calificación (UTC)",
    "hist.col_model": "Modelo",
    "hist.col_mkt": "Mercado",
    "hist.col_ll": "Log loss",
    "hist.col_band": "Banda de margen",
    "hist.band_rank": "Puesto {r}",
    "hist.band_out": "Fuera del top 3",
    "hist.backtest_h": "Backtest histórico walk-forward (2018 a 2025, no oficial)",
    "hist.backtest_body": "Ese backtest está separado de este registro y no suma a ninguna cifra de arriba.",
    "hist.backtest_link": "Ver el método",
    "proof.aria": "Registro oficial 2026",
    "proof.ll_label": "Log loss 2026 del modelo solo",
    "proof.ll_sub": "Mercado {mkt}. Diferencia {gap}, menor es mejor. {n} partidos calificados.",
    "proof.rec_label": "Aciertos y fallos del pick oficial",
    "proof.rec_sub": "{pct} de acierto en {n} partidos. Mercado: {mok}-{mlost} en {mn} partidos ({mpct}).",
    "proof.snap_label": "Última instantánea guardada, jornada",
    "proof.snap_sub": "Guardada {utc}. Archivo con SHA-256 en MANIFEST.json: {sha}.",
    "proof.snap_sub_nosha": "Guardada {utc}.",
    "proof.snap_scope": "El SHA-256 prueba la integridad del archivo, no una atestación.",
    "proof.link_hist": "Historial completo",
    "proof.link_verify": "Cómo verificar",
    "proof.more": "Sobre la huella SHA-256",
    "metrics.lower_better": "menor = mejor",
    "metrics.how": "? Cómo leer estas métricas",
    "metrics.how_body": (
        "Log loss y Brier miden el error de las probabilidades: un valor más bajo es mejor. "
        "El EPA por jugada se lee respecto a 0,00, la media de la NFL. El spread es la línea "
        "de hándicap del mercado, distinta del margen previsto por el modelo. El consenso es "
        "la probabilidad agregada sin margen, tomada al guardar el pick."
    ),
    "metrics.gloss_link": "Glosario del método",
    "game.ens_margin_label": "Margen derivado del mercado (no es un margen independiente del modelo)",
    "game.ens_margin_note": "Se conserva tal como quedó guardado en la instantánea, por transparencia. El margen propio del modelo es el del titular de arriba.",
    # calibration chart
    "calib.x": "Probabilidad prevista (%)",
    "calib.y": "Frecuencia real (%)",
    "calib.aria": "Calibración del modelo solo (sin mercado)",
    "table.hint": "Desliza la tabla hacia los lados para ver todas las columnas.",
    # empty
    "empty.title": "Sin jornada todavía",
    "empty.h1": "Sin jornada",
    "empty.lede": "Aún no hay predicciones publicadas. Se generan cada martes por la mañana.",
    "notfound.title": "Página no encontrada",
    "notfound.h": "Página no encontrada",
    "notfound.lede": "Esa dirección no está en el sitio.",
    "notfound.home": "Inicio en español",
    # method
    "method.title": "Método",
    "method.lede": "Qué número mostramos, de dónde sale, cómo se mide y, sobre todo, lo que todavía no sabemos hacer.",
    "method.number_h": "El número que mostramos",
    "method.number_1": (
        "La predicción principal es la de nuestro <b>modelo solo</b>: ve estadísticas de los "
        "equipos y del partido, pero no mira las cuotas. El mercado aparece al lado como "
        "referencia y para medir en qué partidos discrepamos."
    ),
    "method.number_2": (
        "Esto tiene un coste y lo decimos: en el histórico, el modelo solo acierta menos y calibra "
        "peor que el mercado. Una mezcla de los dos (el «ensemble» que mostrábamos antes) queda "
        "empatada con el mercado, no por encima. Seguimos guardando la mezcla para comparar."
    ),
    "method.col_source": "Fuente",
    "method.col_acc": "Acierto",
    "method.col_brier": "Brier",
    "method.col_ll": "Log loss",
    "method.col_mae": "Error medio del margen",
    "method.col_ats": "Contra el spread",
    "method.number_table_note": (
        "{n} partidos decididos de temporada regular de {a} a {b} ({played} jugados, {ties} "
        "empates excluidos del scoring probabilístico), semana a semana solo con partidos "
        "anteriores. Brier y log loss: menor es mejor."
    ),
    "method.how_h": "Cómo se calcula",
    "method.how_1": (
        'Partimos de los datos públicos de <a href="https://github.com/nflverse">nflverse</a> '
        "(calendarios, jugada a jugada, partes de lesiones). Cada equipo tiene ratings de ataque "
        "y defensa por EPA (puntos esperados añadidos por jugada) en pase y carrera, ajustados por "
        "la calidad del rival, con memoria que decae y regresión a la media entre temporadas. Todo "
        "se calcula con lo que se sabía antes del partido. Sobre esos ratings corren tres modelos:"
    ),
    "method.how_kf": "<b>Kalman:</b> la fuerza ofensiva y defensiva de cada equipo cambia semana a semana, con incertidumbre explícita.",
    "method.how_lgbm": "<b>LightGBM:</b> árboles pequeños con descanso, viaje, QB, clima y ratings.",
    "method.how_elo": "<b>Elo</b> con margen de victoria.",
    "method.weather_2026": "En 2026 las columnas de clima usan valores por defecto.",
    "method.how_stack": (
        "Un ensemble los combina en una probabilidad, un margen y un total, con pesos que se "
        "reajustan cada semana usando solo predicciones anteriores."
    ),
    "method.how_points": (
        "Un simulador de posesiones convierte los puntos esperados de cada equipo en 20.000 "
        "partidos simulados. De ahí salen el rango del 80\u202f% (se descartan el 10\u202f% de los "
        "resultados más bajos y el 10\u202f% de los más altos) y el marcador de ejemplo. El rango es "
        "amplio porque el fútbol americano lo es: dos equipos parejos suelen dar márgenes de "
        "−14 a +14."
    ),
    "method.market_h": "El mercado y las casas de apuestas",
    "method.market_1": (
        "«Mercado» es la probabilidad que implica el consenso de las casas de apuestas que devuelve "
        "The Odds API (regiones de Europa, Reino Unido y EE.\u202fUU., con alguna bolsa de apuestas), "
        "tras quitar el margen de la casa (método de Shin). Si no hay cuotas todavía, es la línea "
        "pre-partido de nflverse (en el backtest histórico 2018-2025 sí es la línea de cierre de nflverse)."
    ),
    "method.market_2": (
        "No mostramos cuotas de casas concretas: la API devuelve operadores de otros países (Francia, "
        "Reino Unido, Suecia, Estados Unidos) y bolsas de apuestas, y no podemos garantizar que "
        "sean las que opera una casa con licencia en España. Por eso solo se enseña el consenso, y "
        "no calculamos valor esperado ni recomendamos apostar."
    ),
    "method.market_3": "La diferencia con el mercado se calcula con los porcentajes tal como los lees: 68\u202f% menos 66\u202f% son 2 puntos.",
    "method.why_h": "La frase de «por qué»",
    "method.why_1": (
        "En los snapshots v1 nuevos, cada ficha muestra dos niveles separados. En la parte visible "
        "aparecen los duelos descriptivos unidad contra unidad (EPA por jugada ajustada por rival "
        "en ataque y EPA permitida por jugada en defensa, con rankings pre-partido 1 a 32 y "
        "desempate alfabético) y el EPA por dropback con memoria exponencial de los quarterbacks "
        "(sin ajuste por rival). El indicador combinado (EPA de ataque más EPA permitida en defensa) "
        "es estrictamente descriptivo, no un efecto causal ni una contribución al margen. En las "
        "primeras jornadas de cada temporada los ratings llevan fuerte encogimiento hacia la media."
    ),
    "method.why_2": (
        "Dentro del detalle técnico se separan cuatro capas sin mezclar modelos distintos: (1) la "
        "agregación exacta del stack del titular (pesos en logit y sesgo para la probabilidad; "
        "pesos NNLS para el margen sobre Elo, Kalman y LightGBM), (2) las contribuciones exactas "
        "TreeSHAP de LightGBM por grupo de variables (solo para LightGBM, nunca para el stack "
        "completo), (3) la descomposición aditiva exacta de Kalman (factor campo más ataque local "
        "frente a defensa visitante menos ataque visitante frente a defensa local) y (4) la "
        "descomposición aditiva de Elo (diferencial de rating más factor campo). Los snapshots "
        "congelados v0 anteriores a este cambio conservan la regla previa sobre entradas."
    ),
    "method.market_4": (
        "Marcamos con filete amarillo las diferencias de {n} puntos o más entre los porcentajes "
        "mostrados. En el histórico 2018-2025 ({n_total} partidos decididos), esa brecha ocurrió "
        "en {n_games} partidos ({share}): el modelo acertó el {model_acc} (IC 95\u202f% por "
        "bloques de 2 semanas: {model_lo} a {model_hi}; log loss {model_ll}) frente al "
        "{market_acc} del cierre de mercado ({market_lo} a {market_hi}; log loss {market_ll}; "
        "diferencia de acierto {gap} puntos, IC {gap_lo} a {gap_hi}). Señala desacuerdo entre "
        "lecturas, no una oportunidad."
    ),
    "method.inj_h": "Lesiones",
    "method.inj_1": (
        "Las bajas notables (Out o Doubtful en el parte oficial) se muestran como contexto con el "
        "valor aproximado del jugador, en puntos de margen por partido, medido sobre su reemplazo. "
        "No cambian ninguna cifra de la predicción."
    ),
    "method.inj_2": (
        "Lo probamos de 2018 a 2025 con validación estricta: la mejora fue pequeña y no "
        "significativa con el 95\u202f%, así que no se conectó. El mercado ya descuenta las bajas."
    ),
    "method.hist_h": "Resultados históricos",
    "method.hist_1": "Simulación semana a semana de {a} a {b}: {n} partidos decididos ({played} regulares jugados, {ties} empates fuera del scoring probabilístico). Nada del futuro entra.",
    "method.hist_note": (
        "«Contra el spread» es el porcentaje de veces que el lado preferido por el modelo cubre la "
        "línea de cierre; con comisión de −110 hace falta un 52,4\u202f% para no perder dinero."
    ),
    "method.season_h": "Por temporada",
    "method.col_season": "Temporada",
    "method.col_season_mo": "Solo modelo (acierto / LL)",
    "method.col_season_ens": "Mezcla (acierto / LL)",
    "method.col_season_mkt": "Mercado (acierto / LL)",
    "method.season_note": "Cada celda muestra acierto y log loss en los mismos partidos decididos de esa temporada.",
    "method.calib_h": "Calibración",
    "method.calib_1": "Cuando decimos 70\u202f%, ¿gana el 70\u202f% de las veces? Cada punto es un tramo de probabilidad; su tamaño indica cuántos partidos hay. Sobre la diagonal punteada la calibración sería perfecta.",
    "method.calib_2": "Los tramos extremos tienen pocos partidos y se mueven mucho por azar.",
    "method.verdict": (
        "¿Le ganamos a la línea de cierre? No. El modelo solo tiene log loss {mo} frente a {mkt} "
        "del cierre (claramente por detrás en bloques de 1, 2 y 4 semanas). La mezcla ({ens}) "
        "tampoco demuestra ventaja frente al cierre."
    ),
    "method.verdict_bt": (
        "¿Le ganamos a la línea de cierre? No. La mezcla tiene un log loss de {ens} frente a {mkt} "
        "del cierre: no demuestra ventaja frente al mercado."
    ),
    "method.limits_h": "Límites",
    "method.limit_1": "El objetivo realista es un 65 a 70\u202f% de aciertos directos. Nadie con un método público está cerca del 90\u202f%; quien lo promete suele usar datos del futuro sin darse cuenta.",
    "method.limit_2": "No tenemos ventaja demostrada sobre el mercado. Para ganarle hace falta información que él no tenga y probarla fuera de muestra.",
    "method.limit_3": "El QB titular de partidos futuros es el previsto en el calendario. Las bajas solo se conocen con el parte de la semana.",
    "method.limit_4": "El simulador cuenta posesiones, no jugadas: no modela safeties, touchdowns defensivos, reloj, lesiones durante el partido ni clima.",
    "method.limit_5": "Hay pocas temporadas con datos jugada a jugada (desde 2015): los modelos de árboles se sobreajustan con facilidad.",
    "method.gloss_h": "Glosario",
    "method.gloss_spread_t": "Spread",
    "method.gloss_spread": (
        "Línea de hándicap en puntos del mercado. No es el margen previsto por el modelo: "
        "el margen del titular es la diferencia de puntos esperados, siempre a favor del favorito."
    ),
    "method.gloss_epa_t": "EPA",
    "method.gloss_epa": (
        "Puntos esperados añadidos por jugada respecto al estado previo de down y distancia. "
        "0,00 es la media de la NFL. No son puntos reales del marcador ni una prueba causal."
    ),
    "method.gloss_brier_t": "Brier",
    "method.gloss_brier": (
        "Error cuadrático medio de las probabilidades frente a resultados binarios. Menor es mejor."
    ),
    "method.gloss_ll_t": "Log loss",
    "method.gloss_ll": (
        "Puntuación de acierto de las probabilidades que penaliza con fuerza los fallos "
        "demasiado seguros. Menor es mejor. No es el porcentaje de aciertos."
    ),
    "method.gloss_cons_t": "Consenso",
    "method.gloss_cons": (
        "Probabilidad agregada de las casas, sin margen, en el momento de guardar el pick. "
        "Es distinta de la línea de nflverse guardada con el calendario."
    ),
    "method.gloss_ens_t": "Ensemble",
    "method.gloss_ens": "Combinación de varios modelos con pesos aprendidos de predicciones anteriores.",
    "method.gloss_sim_t": "Simulaciones",
    "method.gloss_sim": "20.000 partidos simulados por posesiones para cada partido real.",
    "method.gloss_pp_t": "Puntos de probabilidad",
    "method.gloss_pp": "Diferencia entre dos porcentajes: de 66\u202f% a 68\u202f% hay 2 puntos.",
    "method.gloss_shin_t": "Sin margen de la casa",
    "method.gloss_shin": "Las cuotas llevan una comisión; se quita para que las probabilidades sumen 100\u202f%.",
    "method.privacy_h": "Privacidad y analítica",
    "method.privacy_off": (
        "En esta compilación la analítica externa está desactivada: la página no carga scripts de "
        "terceros, no realiza peticiones de red salientes (política CSP connect-src 'none') ni "
        "instala cookies de seguimiento."
    ),
    "method.privacy_on": (
        "En esta compilación está activada la medición opt-in de GoatCounter (código {code}). Al "
        "cargar una página, tu navegador envía una petición a gc.zgo.at y a "
        "{code}.goatcounter.com con la ruta visitada, la referencia, el agente de usuario, el "
        "tamaño de ventana y la dirección IP, que GoatCounter utiliza de forma transitoria para "
        "calcular un hash diario de sesión sin guardar cookies."
    ),
    "method.privacy_law": (
        "No usar cookies no equivale a estar exento de obligaciones de privacidad o protección de "
        "datos (como el RGPD): cuando la analítica externa está activada, el navegador transmite "
        "metadatos de petición a un tercero y el responsable del sitio debe informar de ello y "
        "evaluar su base jurídica antes de habilitarla."
    ),
    "method.cl_h": "Historial de decisiones e ideas descartadas",
    "method.cl_intro": (
        "Solo entra en producción un cambio que mejora el log loss del modelo propio frente a "
        "su referencia con el intervalo de confianza del 95\u202f% estrictamente por debajo de "
        "cero (y ajuste Holm-Bonferroni cuando se prueban varios brazos). Todo lo demás se "
        "documenta como descartado."
    ),
    "method.cl_m1": (
        "<b>Base adoptada (2015 a 2025):</b> temporadas cerradas fijadas por huella digital, "
        "con solo modelo en 0,6337 de log loss (Brier 0,2213), mezcla en 0,6111 (0,2116) y "
        "mercado de cierre en 0,6097 (0,2111) sobre 2133 partidos decididos."
    ),
    "method.cl_m2": (
        "<b>Registro y verificación:</b> instantáneas inmutables antes del saque con firma "
        "SHA-256, atestaciones Sigstore, tira de registro 2026, proyección de Playoffs "
        "(10.000 simulaciones sin cuotas) y feed RSS estático."
    ),
    "method.cl_m3": (
        "<b>Contexto visual y archivo previo al partido:</b> captura automática de QB titular "
        "y previsión meteorológica (Open-Meteo, CC BY 4.0) y tarjeta de emparejamiento con "
        "cinco familias de datos CC BY 4.0 retrasadas una semana."
    ),
    "method.cl_summary": "Ver tabla de hipótesis evaluadas y descartadas (NO-GO)",
    "method.cl_col_cand": "Candidato",
    "method.cl_col_delta": "Δ LL (IC 95\u202f%)",
    "method.cl_col_res": "Estado",
    "method.cl_r_inj": "Lesiones (con menos sin)",
    "method.cl_r_inj_d": "−0,0028 [−0,0056; +0,0000]",
    "method.cl_r_inj_s": "No cableado (toca cero)",
    "method.cl_r_cap1": "Pesos suma ≤ 1 (mo_cap1)",
    "method.cl_r_cap1_d": "−0,0007 [−0,00190; +0,00052]",
    "method.cl_r_cap1_s": "No cableado (E3 excluido)",
    "method.cl_r_pbp": "Simulador jugada a jugada",
    "method.cl_r_pbp_d": "+0,0130 [+0,0046; +0,0214]",
    "method.cl_r_pbp_s": "Descartado (empeora)",
    "method.cl_r_e2": "Margen Stern-normal (E2)",
    "method.cl_r_e2_d": "−0,0005 [−0,0034; +0,0023]",
    "method.cl_r_e2_s": "FAIL (cosecha previa)",
    "method.cl_r_p31": "Valoración de QB (P3.1, brazo C)",
    "method.cl_r_p31_d": "−0,0002 [−0,0009; +0,0005]",
    "method.cl_r_p31_s": "NO-GO (Holm p = 1,0000)",
    "method.cl_r_p32": "Familia redundante de unidades (P3.2)",
    "method.cl_r_p32_d": "Spearman [−0,032; +0,009]",
    "method.cl_r_p32_s": "NO-GO (auditoría)",
    "method.cl_r_wa": "Clima sin temp/viento (arm_a)",
    "method.cl_r_wa_d": "+0,0002 [−0,0003; +0,0008]",
    "method.cl_r_wa_s": "NO-GO (provisional)",
    "method.cl_r_wb": "Clima relleno 58\u202fF / 7\u202fmph (arm_b)",
    "method.cl_r_wb_d": "+0,0005 [+0,0001; +0,0008]",
    "method.cl_r_wb_s": "NO-GO (provisional)",
    "method.cl_r_p32b": "Tasas PBP (P3.2b) y datos CC BY-SA",
    "method.cl_r_p32b_d": "ICs cruzan cero",
    "method.cl_r_p32b_s": "NO-GO modelo (solo visual)",
    "method.cl_note": (
        "Evaluado sobre 2133 partidos decididos de 2018 a 2025 (2119 en el simulador jugada a "
        "jugada), bootstrap por bloques de 2 semanas. Las auditorías E2 y P3.1 conservan la "
        "cosecha previa de datos. Descanso y viaje (P3.3) también se descartaron en la "
        "descomposición de errores."
    ),
    "method.footer": 'Todo el código y los datos de salida están en <a href="{repo}">{repo}</a> bajo licencia MIT.',
    # Open Graph and SEO metadata
    "og.tagline": "Modelo propio sin mercado. Picks guardados antes del saque.",
    "og.home_title": "Pronósticos NFL",
    "og.home_sub": "Jornada {week}, temporada {season}",
    "og.home_empty": "Sin jornada publicada todavía",
    "og.week_title": "Jornada {week}",
    "og.week_sub": "Temporada NFL {season}",
    "og.games_label": "partidos",
    "og.flags_label": "desacuerdos >= {n} pts",
    "og.featured_label": "PARTIDOS DESTACADOS",
    "og.alt_home": "ensemblitz: pronósticos NFL de la semana actual",
    "og.alt_week": "ensemblitz: pronósticos NFL de la jornada {week}, temporada {season}",
    "og.alt_game": "ensemblitz: {away} en {home}, jornada {week} de {season}",
    "og.alt_history": "ensemblitz: historial de picks guardados antes del saque",
    "og.alt_method": "ensemblitz: método, backtest y límites",
    "feed.title": "ensemblitz: pronósticos NFL",
    "feed.description": (
        "Jornadas publicadas de la NFL, con el número de partidos y el recuento de aciertos "
        "cuando la jornada ya está jugada."
    ),
    "feed.item_title": "Jornada {week} ({season}): {n} partidos",
    "feed.item_desc": (
        "Pronósticos publicados de la jornada {week} de {season}: {n} partidos. "
        "El detalle está en la página de la jornada."
    ),
    "feed.item_title_partial": "Jornada {week} ({season}): {played} de {n} partidos jugados",
    "feed.item_desc_partial": (
        "Jornada {week} de {season}: {n} partidos publicados, {played} ya jugados, "
        "{ok} aciertos del modelo en {graded} partidos decididos."
    ),
    "feed.item_title_tied": "Jornada {week} ({season}): aciertos {ok} de {graded} decididos",
    "feed.item_desc_tied": (
        "Resultado de la jornada {week} de {season}: {n} partidos jugados, empates: {ties}. "
        "El modelo acertó {ok} de {graded} partidos decididos."
    ),
    "feed.item_title_graded": "Jornada {week} ({season}): {ok} aciertos en {n} partidos",
    "feed.item_desc_graded": (
        "Resultado de la jornada {week} de {season}: el modelo acertó {ok} de {n} partidos."
    ),
    "og.desc_week": (
        "Pronósticos NFL de la jornada {week} ({season}): probabilidades del modelo sin mercado, "
        "puntos esperados, margen y total."
    ),
    "og.desc_history": (
        "Historial público de picks de la NFL guardados antes del saque, sin editar después."
    ),
    "og.desc_method": (
        "Cómo calcula ensemblitz sus pronósticos NFL, resultados históricos 2018-2025, "
        "calibración y límites."
    ),
    # privacy and local storage
    "privacy.h": "Privacidad",
    "privacy.storage": (
        "Este sitio no instala cookies de seguimiento. Solo guarda hasta tres preferencias en el "
        "almacenamiento local de tu navegador (<code>localStorage</code>): <code>ens-theme</code> "
        "(tema claro u oscuro), <code>ens-lang</code> (idioma español o inglés) y "
        "<code>ens-team</code> (tu equipo seguido de la NFL). Esos valores permanecen en tu "
        "dispositivo, no se envían a ningún servidor y puedes borrarlos en cualquier momento "
        "desde los ajustes del navegador."
    ),
    "privacy.hosting": (
        "No usar cookies no equivale a carecer de obligaciones o consideraciones de privacidad. "
        "Las páginas estáticas se sirven desde GitHub Pages, que como proveedor de alojamiento "
        "puede procesar metadatos técnicos estándar de la petición HTTP (como la dirección IP o "
        "el agente de usuario) conforme a la declaración de privacidad de GitHub. El comprobador "
        "SHA-256 de la página de verificación procesa el archivo íntegramente en tu navegador sin "
        "enviarlo a ningún servidor."
    ),
    # verify page
    "verify.title": "Verificar",
    "verify.description": (
        "Comprueba la huella SHA-256 de cualquier snapshot publicado frente a "
        "predictions/MANIFEST.json y aprende a verificar las atestaciones en terminal."
    ),
    "verify.lede": (
        "Cada jornada se publica como un archivo JSON inmutable registrado en "
        "predictions/MANIFEST.json. Aquí puedes calcular el SHA-256 en el navegador o en "
        "terminal, y comprobar la procedencia con GitHub CLI."
    ),
    "verify.read_aria": "Resumen de verificación",
    "verify.read_count": "archivos registrados en MANIFEST.json",
    "verify.scope_h": "Qué prueba cada comprobación",
    "verify.scope_browser": (
        "<b>En el navegador (solo SHA-256):</b> esta página calcula únicamente la huella "
        "criptográfica SHA-256 del archivo que selecciones y la compara con la copia incrustada "
        "de <code>predictions/MANIFEST.json</code>. <b>No verifica firmas Sigstore ni "
        "atestaciones de GitHub en el navegador.</b>"
    ),
    "verify.scope_attest": (
        "<b>Con <code>gh attestation verify</code> (integridad y procedencia):</b> las "
        "atestaciones de GitHub y las huellas SHA-256 demuestran integridad del archivo y "
        "procedencia del flujo de publicación (que el archivo fue generado por el workflow del "
        "repositorio y no se alteró después). <b>No demuestran corrección estadística, validez "
        "del modelo ni ventaja predictiva.</b>"
    ),
    "verify.checker_h": "Comprobador local de SHA-256",
    "verify.checker_lede": (
        "Selecciona un archivo <code>.json</code> descargado del repositorio. El cálculo se "
        "ejecuta en tu dispositivo con Web Crypto API (<code>crypto.subtle.digest</code>) y no "
        "realiza ninguna llamada de red."
    ),
    "verify.file_label": "Seleccionar archivo JSON de predicciones",
    "verify.noscript": (
        "Activa JavaScript para calcular el SHA-256 en el navegador, o utiliza los comandos de "
        "terminal que figuran más abajo."
    ),
    "verify.idle": "Elige un archivo JSON para calcular su SHA-256 y compararlo con predictions/MANIFEST.json.",
    "verify.status_match": "Coincide con MANIFEST.json",
    "verify.status_mismatch": "No figura en MANIFEST.json",
    "verify.status_error": "No se pudo calcular el SHA-256",
    "verify.status_unsupported": "Web Crypto API (crypto.subtle) no está disponible en este contexto del navegador.",
    "verify.res_file": "Archivo",
    "verify.res_sha": "SHA-256 calculado",
    "verify.res_paths": "Ruta coincidente",
    "verify.res_match_note": (
        "Huella SHA-256 idéntica a la registrada en predictions/MANIFEST.json. Esta comprobación "
        "en el navegador no verifica firmas Sigstore; usa gh attestation verify para comprobar "
        "la procedencia."
    ),
    "verify.res_mismatch_note": (
        "El SHA-256 calculado no coincide con ningún archivo de la copia incrustada de "
        "predictions/MANIFEST.json."
    ),
    "verify.cli_h": "Verificación completa en terminal (gh attestation verify)",
    "verify.cli_lede": (
        "Para comprobar las firmas criptográficas Sigstore y la procedencia de GitHub Actions, "
        "descarga el archivo y ejecuta GitHub CLI tanto sobre el manifiesto como sobre el "
        "snapshot concreto:"
    ),
    "verify.cli_manifest_label": "1. Verificar el manifiesto (predictions/MANIFEST.json):",
    "verify.cli_snapshot_label": "2. Verificar un snapshot individual:",
    "verify.cli_note": "Procedimiento completo del registro inmutable en",
    "verify.hash_cli": "Para recalcular la huella SHA-256 de un snapshot descargado:",
    "verify.manifest_h": "Snapshots registrados en predictions/MANIFEST.json",
    "verify.manifest_lede": "Listado completo de rutas y huellas SHA-256 publicadas en el repositorio.",
    "verify.col_path": "Archivo",
    "verify.col_sha": "SHA-256",
    "verify.col_link": "Repositorio",
    "verify.view_gh": "Ver en GitHub",
    "verify.empty": "Todavía no hay archivos registrados en predictions/MANIFEST.json.",
    # season projections and playoff leverage
    "nav.playoffs": "Playoffs",
    "po.title": "Proyecciones de temporada",
    "po.desc": (
        "Probabilidad de cada equipo de la NFL de llegar a playoffs, ganar su división y "
        "conseguir el primer puesto, a partir de 10.000 temporadas simuladas."
    ),
    "po.lede": (
        "Cómo puede acabar la temporada regular: playoffs, título de división, primer puesto "
        "(descanso en la primera ronda) y victorias esperadas de los 32 equipos."
    ),
    "po.read_aria": "Resumen de la proyección",
    "po.read_sims": "temporadas simuladas",
    "po.read_games": "partidos por jugar",
    "po.read_week": "primera jornada por jugar",
    "po.empty": "Todavía no hay picks publicados de esta temporada, así que no hay proyección.",
    "po.lt1": "<1\u202f%",
    "po.gt99": ">99\u202f%",
    "po.conf_AFC": "Conferencia Americana",
    "po.conf_NFC": "Conferencia Nacional",
    "po.div_East": "Este",
    "po.div_North": "Norte",
    "po.div_South": "Sur",
    "po.div_West": "Oeste",
    "po.caption": (
        "{conf}: probabilidad de playoffs, de título de división y de primer puesto, y "
        "victorias esperadas, ordenado por probabilidad de playoffs."
    ),
    "po.col_team": "Equipo",
    "po.col_record": "Balance",
    "po.col_playoffs": "Llega a playoffs",
    "po.col_division": "Gana la división",
    "po.col_seed1": "Primer puesto",
    "po.col_wins": "Victorias esperadas",
    "po.method_h": "Cómo se calcula",
    "po.method_1": (
        "Cada uno de los {games} partidos que faltan se simula {sims} veces (semilla {seed})."
    ),
    "po.cov_through": (
        "Los resultados hasta la jornada {through} están fijados ({played} partidos con resultado)."
    ),
    "po.cov_partial_one": (
        "Los resultados hasta la jornada {through} están fijados, y también 1 partido ya jugado "
        "de la jornada {week} ({played} partidos con resultado)."
    ),
    "po.cov_partial": (
        "Los resultados hasta la jornada {through} están fijados, y también {n} partidos ya "
        "jugados de la jornada {week} ({played} partidos con resultado)."
    ),
    "po.cov_open_one": (
        "Hay 1 partido ya jugado de la jornada {week} ({played} partidos con resultado)."
    ),
    "po.cov_open": (
        "Hay {n} partidos ya jugados de la jornada {week} ({played} partidos con resultado)."
    ),
    "po.cov_complete": "La temporada regular está completa: los {played} resultados están fijados.",
    "po.method_2_frozen": (
        "La jornada {week} usa los picks guardados el {when}: la misma probabilidad del modelo "
        "que muestra la página de la jornada. Las jornadas posteriores son proyecciones previas "
        "al guardado: salen de la fuerza Elo de cada equipo y de la ventaja de local, no de "
        "picks guardados, y cambiarán con cada resultado."
    ),
    "po.method_2_open": (
        "Todavía no hay picks guardados para la jornada {week}. Esa jornada y las siguientes "
        "son proyecciones previas al guardado: salen de la fuerza Elo de cada equipo y de la "
        "ventaja de local, y cambiarán con cada resultado."
    ),
    "po.method_3": (
        "100\u202f% y 0\u202f% significan que las {sims} temporadas simuladas coincidieron. Menos de "
        "1\u202f% y más de 99\u202f% significan que al menos una temporada difirió."
    ),
    "po.method_4": (
        "Los empates se deshacen por porcentaje de victorias, enfrentamiento directo (o barrido "
        "en empates entre divisiones), balance de división, balance de conferencia, fuerza de "
        "las victorias y fuerza del calendario. No es el procedimiento oficial completo de la "
        "NFL: partidos comunes, puntos netos y el sorteo final se sustituyen por un sorteo "
        "con semilla fija, y el procedimiento no se reinicia cuando un equipo sale de un empate "
        "de varios. Los partidos por jugar acaban en victoria o derrota; no se simulan empates."
    ),
    "po.method_5": (
        "No son picks: no se puntúan y se recalculan en cada publicación. No usan el mercado."
    ),
    "lev.title": "Partidos que mueven los playoffs",
    "lev.lede": (
        "Los partidos de esta jornada cuyo resultado más cambia las opciones de playoffs de un "
        "equipo. Los porcentajes salen de la proyección de temporada, que usa los picks "
        "guardados de esta jornada."
    ),
    "lev.side": (
        "{team}: {win} de llegar a playoffs si gana, {loss} si pierde (diferencia de {swing} "
        "puntos porcentuales)."
    ),
    "lev.link": "Ver la proyección completa de la temporada",
    "po.lev_h": "Qué se juega esta jornada",
    "po.lev_lede": (
        "Los 8 partidos de la semana {week} que más mueven la probabilidad simulada de llegar a "
        "playoffs. Cada barra va de si pierde (círculo hueco) a si gana (punto relleno); son "
        "simulaciones condicionadas con desempates aproximados."
    ),
    "po.lev_loss": "Si pierde",
    "po.lev_win": "Si gana",
    "po.lev_side": "{loss} si pierde, {win} si gana (+{swing} pp)",
    "stakes.h": "Contexto de playoffs (semana {week})",
    "stakes.low": "Sin opciones relevantes",
    "stakes.race": "En plena lucha",
    "stakes.high": "Posición relativamente asegurada",
    "stakes.high_note": "el puesto o el descanso aún pueden cambiar",
    "stakes.note": (
        "Simulación condicionada con corte en la semana {week} y desempates aproximados. "
        "No es una clasificación ni eliminación matemática oficial."
    ),
    "stakes.link": "Ver proyección de playoffs",
    "radar.h": "Modelo y mercado, partido a partido",
    "radar.lede": (
        "Cada fila es un partido. El eje es la probabilidad de victoria del local, de 0\u202f% a "
        "100\u202f%. El punto hueco es el mercado; el punto lleno es el modelo. Orden: mayor "
        "diferencia primero."
    ),
    "radar.mkt": "Mercado",
    "radar.model": "Modelo",
    "radar.gap_h": "Dif.",
    "radar.axis_note": (
        "Por encima de 50\u202f% el local es favorito; por debajo, el visitante. El código de la "
        "derecha es el local. La cifra final es la resta de los dos porcentajes impresos."
    ),
    "radar.tip_model": "Modelo, victoria local {p}",
    "radar.tip_mkt": "Mercado, victoria local {p}",
    "radar.tip_gap": "Diferencia {d} puntos",
    "radar.row_aria": (
        "{away} en {home}: modelo {model} de victoria local, mercado {mkt}, diferencia {d} puntos"
    ),
    "shap.h": "De dónde sale el margen de LightGBM",
    "shap.lede": (
        "Solo el margen LightGBM, local menos visitante: positivo empuja hacia {home}, "
        "negativo hacia {away}. No es el margen del titular ni la línea de mercado."
    ),
    "shap.vs_headline": (
        "El margen LightGBM es {lgbm} puntos ({home} menos {away}). El margen impreso del "
        "titular es {headline}."
    ),
    "shap.news_note": (
        "Hay un ajuste de noticias aplicado a la mezcla con mercado. No entra en este "
        "desglose de LightGBM ni en el número del titular."
    ),
    "shap.base": "Valor base de LightGBM",
    "shap.pred": "Predicción LightGBM",
    "shap.round": "Redondeo",
    "shap.base_desc": (
        "Valor de partida de la predicción de LightGBM antes de sumar los aportes de las variables."
    ),
    "shap.pred_desc": "Margen final del componente LightGBM, local menos visitante.",
    "shap.round_desc": "Residuo entre la suma de los grupos y el margen predicho, por redondeo.",
    "shap.extra_desc": "Grupo de variables de LightGBM.",
    "shap.tip_delta": "Aporte {d} puntos",
    "shap.tip_cum": "Margen acumulado {v}",
    "shap.fav_home": "Empuja hacia {team}",
    "shap.fav_away": "Empuja hacia {team}",
    "shap.read": (
        "Las barras avanzan desde el total anterior. El cero está marcado. Positivo favorece "
        "a {home}; negativo, a {away}."
    ),
    "shap.residue": "La suma y la predicción difieren en {v} por redondeo.",
    "shap.raw_h": "Cifras exactas en el detalle técnico",
    "shap.raw_note": (
        "Las tablas exactas de LightGBM y del stack siguen en el detalle técnico, al final de la página."
    ),
    "grp_desc_pass_game": "Aporte del juego aéreo, medido con EPA de pase.",
    "grp_desc_rush_game": "Aporte del juego terrestre, medido con EPA de carrera.",
    "grp_desc_efficiency": "Aporte de la tasa de éxito de cada equipo.",
    "grp_desc_qb": "Aporte del quarterback: EPA por dropback y cambios de titular.",
    "grp_desc_team_strength": "Aporte de la fuerza previa de cada equipo, según Kalman y Elo.",
    "grp_desc_situational": "Aporte de descanso, viaje, campo y clima.",
    "blend.h": "Cómo se mezclan Elo, Kalman y LightGBM",
    "blend.lede": (
        "El margen del stack sin mercado es la suma de tres aportes. Cada aporte es el peso "
        "del componente por su propio margen, local menos visitante. El margen impreso del "
        "titular sale de los puntos esperados ya redondeados."
    ),
    "blend.col_comp": "Componente",
    "blend.col_weight": "Peso",
    "blend.col_contrib": "Aporte",
    "blend.bar_note": (
        "Las barras muestran la magnitud relativa entre los tres componentes, no porcentajes del "
        "margen final."
    ),
    "blend.tip_contrib": "Aporte al margen {d}",
    "blend.tip_weight": "Peso {w}",
    "blend.tip_sum": "Suma de aportes {v}",
    "blend.sum": "Suma de aportes: {v} ({home} menos {away}).",
    "blend.vs_printed": (
        "El margen impreso del titular es {printed}, calculado con los puntos esperados ya "
        "redondeados. La suma del stack es {sum}."
    ),
    "blend.prob_note": (
        "La probabilidad del titular usa otra mezcla, en logit, más un sesgo. Esa cuenta está "
        "en el detalle técnico."
    ),
}

EN: dict[str, str] = {
    "na": "n/a",
    "even": "even",
    "tie": "tie",
    "night_thu": "Thursday night",
    "night_mon": "Monday night",
    "night_sun": "Sunday night",
    "status_out": "Out",
    "status_doubtful": "Doubtful",
    "status_questionable": "Questionable",
    "status_returning": "Returning",
    "status_other": "Update",
    "site.title": "NFL predictions",
    "site.description": (
        "Who wins each NFL game, by how much and how many points to expect, from our own model "
        "set against the betting market. Picks are saved before kickoff."
    ),
    "nav.skip": "Skip to content",
    "nav.home_aria": "ensemblitz, home",
    "nav.aria": "Sections",
    "nav.week": "Week",
    "nav.history": "Record",
    "nav.method": "Method",
    "nav.verify": "Verify",
    "nav.code": "Code",
    "nav.data_of": "Data from {when}",
    "nav.lang_aria": "Leer esta página en español",
    "nav.theme_aria": "Switch between light and dark theme",
    "foot.generated": "Latest picks saved {when}. Picks are saved before kickoff and never edited.",
    "foot.license": "MIT license. Data from nflverse under CC-BY 4.0. Typefaces IBM Plex Sans and Paper Mono under the SIL OFL.",
    "week.title": "Week {week}",
    "week.h1": "Week {week}",
    "week.lede": (
        "{season} NFL season: win probabilities, expected points and margins from our own "
        "statistical model without betting odds, saved before kickoff. Every forecast sits beside "
        "the market as a reference; all times ET."
    ),
    "week.read_aria": "Week summary",
    "week.read_games": "games this week",
    "week.read_flags": "games where we differ from the market",
    "week.read_next": "{away} at {home}",
    "week.read_next_live": "until {away} at {home}",
    "week.read_hits": "picks correct",
    "week.nav": "Weeks",
    "week.nav_aria": "Weeks",
    "week.nav_item": "Week {w}",
    "week.legend": (
        "Expected points per team and, in brackets, the range covering 80% of the simulated "
        "outcomes."
    ),
    "week.legend_flag": "Cobalt bar: our probability is {n} points or more away from the market's (a reading gap, not an edge).",
    "week.legacy": (
        "Some games this week were saved before the model change and show the pick of that time, "
        "which blended the model with the market. Each one says so."
    ),
    "filter.label": "Filter games",
    "filter.all": "All",
    "filter.flags": "Where we differ from the market",
    "filter.team": "My team",
    "filter.empty": "No games match the active filters.",
    "team.label": "Follow team",
    "team.none": "None",
    "cols.time": "Time",
    "cols.game": "Game",
    "cols.win": "Winner",
    "cols.points": "Expected points",
    "cols.margin": "Margin",
    "cols.total": "Total",
    "day.games_one": "{n} game",
    "day.games_n": "{n} games",
    "day.night": "{night}",
    "notes.aria": "Notes",
    "notes.saved": "Picks saved {when}.",
    "notes.market_books": (
        '"Market" on this page is the pre-game consensus (The Odds API, margin removed). '
        "The record uses a different reference: the line saved with each pick."
    ),
    "notes.market_nflverse": (
        '"Market" on this page is the pre-game nflverse line, margin removed, because this week '
        "has no pre-game consensus. The record uses the line saved with each pick."
    ),
    "notes.method": "How we measure it.",
    "notes.disclaimer": "This is a statistics exercise, not betting advice.",
    "card.at": "at",
    "card.wins": "{team} wins",
    "card.win_aria": "{team} wins with a probability of {p}",
    "card.market": "Market: {p} (us {d})",
    "card.market_flagged": "Market: {p}",
    "card.final": "Final: {away} {a}, {home} {h}.",
    "card.hit": "Pick correct.",
    "card.miss": "Pick missed.",
    "card.hit_short": "Hit",
    "card.miss_short": "Miss",
    "card.absences": "Notable absences: {list}.",
    "card.absence_item": "{player} ({team}, {status}, {pts} pts)",
    "card.absences_note": "Context: not included in the number.",
    "card.band_happened": "This happened.",
    "card.band_outside": "The result landed outside these three.",
    "band.away_22p": "{team} by 22 or more",
    "band.away_15_21": "{team} by 15 to 21",
    "band.away_15": "{team} by 15 or more",
    "band.away_8_14": "{team} by 8 to 14",
    "band.away_4_7": "{team} by 4 to 7",
    "band.away_1_7": "{team} by 1 to 7",
    "band.away_1_3": "{team} by 1 to 3",
    "band.tie": "Tie",
    "band.home_1_3": "{team} by 1 to 3",
    "band.home_1_7": "{team} by 1 to 7",
    "band.home_4_7": "{team} by 4 to 7",
    "band.home_8_14": "{team} by 8 to 14",
    "band.home_15_21": "{team} by 15 to 21",
    "band.home_15": "{team} by 15 or more",
    "band.home_22p": "{team} by 22 or more",
    "game.bands_h": "Most likely margins",
    "game.bands_note": "The three margins with the most weight in the score simulation. A tie is its own band.",
    "news.title": "Latest news",
    "news.note": "Context: not applied to the forecast figures.",
    "news.source": "source",
    "game.description": "{away} at {home}: {fav} wins with {p}. Expected points, margin, total and context.",
    "game.week_ctx": "Week {week}, {season} season.",
    "game.tz_note": "ET",
    "game.read_aria": "Game summary",
    "game.margin_of": "margin, {txt}",
    "game.total_label": "total points",
    "game.market_label": "market probability",
    "game.legacy": (
        "This game was saved before the model change: its pick blended the model with the market "
        "and has no per-team ranges."
    ),
    "game.points_h": "Expected points",
    "game.col_team": "Team",
    "game.col_exp": "Expected",
    "game.col_range": "80% range",
    "game.row_margin": "Margin",
    "game.row_total": "Total",
    "game.margin_range": "{lo} to {hi}",
    "game.range_note": "The range leaves out the lowest 10% and the highest 10% of the simulated outcomes.",
    "game.example": (
        "An example score: {away} {a}, {home} {h}. It is one of many possible scores and none "
        "reaches 2% probability."
    ),
    "game.market_h": "Against the market",
    "game.ours": "Our model",
    "game.market": "Market",
    "game.diff": "Difference",
    "game.market_src_label": "Source",
    "game.market_src_odds_api": "The Odds API consensus ({n} operators, margin removed)",
    "game.market_src_nflverse_pre": "Pre-game nflverse line (margin removed)",
    "game.market_src_nflverse_close": "Historical nflverse line (margin removed)",
    "game.market_time_fetched": "Fetched {when} (The Odds API cache).",
    "game.market_time_captured": "Captured {when} (quote snapshot).",
    "game.market_time_read": "Read {when} (at prediction generation).",
    "game.ref_line_h": "Reference line (nflverse)",
    "game.line": "Spread and total",
    "game.line_total": "total {v}",
    "game.ref_line_note": "From the pre-game nflverse schedule; a separate source from The Odds API win-probability consensus.",
    "game.market_src_books": "The market is the consensus of {n} operators (The Odds API), with their margin removed.",
    "game.market_src_nflverse": "The market is the pre-game nflverse line, with its margin removed.",
    "game.market_note": "It is only a reference: we do not use its numbers to compute ours.",
    "game.flag_text": (
        "The model gives {fav} {ours} and the market {mkt}: a gap of {d} points. In 2018-2025, on "
        "gaps of {n} points or more ({n_games} of {n_total} games), the model was right {model_acc} "
        "of the time (95% CI: {model_lo} to {model_hi}) against {market_acc} for the historical "
        "market ({market_lo} to {market_hi}). This mark flags a reading disagreement, not an edge."
    ),
    "week.gap_warn": "Strong disagreement with the market: {n} points or more",
    "game.gap_h": "Where we strongly disagree with the market: {n} points or more",
    "game.gap_stats_aria": "Historical accuracy when the gap is {n} points or more",
    "game.gap_model": "Model alone",
    "game.gap_market": "Market",
    "game.gap_ci": "95% CI: {lo} to {hi}",
    "game.gap_body": (
        "In {n_games} of {n_total} decided 2018-2025 games ({share}) the gap was {n} points or "
        "more. In those games the market was right {market_acc} of the time and the model alone "
        "{model_acc}: a difference of {gap} points (95% CI: {gap_lo} to {gap_hi}, 2-week blocks)."
    ),
    "game.gap_caveat": (
        "The gap may reflect factors the model does not capture. It is not a value signal and not "
        "a betting recommendation."
    ),
    "game.close_text": "The model gives {fav} {ours} and the market {mkt}: similar readings.",
    "game.context_h": "Context",
    "game.absences_h": "Notable absences",
    "game.absence": "{player} ({team}): {status}. Approximate value: {pts} points of margin per game.",
    "game.absences_note": (
        "This is context and is not part of the numbers above. The points estimate the player's "
        "value over a replacement. In 2018 to 2025 tests, adjusting the number for injuries did "
        "not improve the forecast significantly."
    ),
    "game.dist_h": "How much it can vary",
    "game.chart_margin": "Simulated margin (home minus away)",
    "game.chart_total": "Simulated total points",
    "game.dist_note": "Each bar is the frequency of one outcome among thousands of simulated games.",
    "game.tech_h": "Technical detail",
    "game.tech_src": "Source",
    "game.tech_prob": "{team} probability",
    "game.tech_note": "The first three models make up the headline number. LightGBM on top of the market and the blend take the pre-game nflverse reference as input.",
    "game.back": "Back to week {week}",
    "game.copy_link": "Copy link",
    "game.copied": "Link copied",
    "game.copy_fail": "Could not copy link",
    "fact.rest": "Rest",
    "fact.rest_v": "{home} {h} days, {away} {a} days",
    "fact.trip": "Visitor's trip",
    "fact.trip_v": "{away}, {km} km",
    "fact.qb": "Starting QB",
    "fact.qb_change": "starter changed for {teams}",
    "fact.qb_same": "no change since the last game",
    "fact.venue": "Stadium",
    "fact.venue_dome": "Dome or closed roof",
    "fact.venue_open": "Outdoors, {temp}, wind {wind}",
    "fact.venue_open_nowx": "Outdoors. The forecast weather is not in the model yet",
    "pit.h": "Captures before kickoff",
    "pit.captured": "Captured at {when}.",
    "pit.movement_h": "Changes captured before kickoff",
    "pit.qb": "Projected QB",
    "pit.qb_v": "{away}: {away_qb}; {home}: {home_qb}",
    "pit.wx": "Forecast weather",
    "pit.wx_v": "{temp}, wind {wind}, gusts {gust}, rain chance {prob}, {precip} mm.",
    "pit.roof_dome": "Dome.",
    "pit.roof_closed": "Closed roof.",
    "pit.roof_open": "Open roof.",
    "pit.roof_outdoors": "Outdoors.",
    "pit.changed": "changed since the previous capture",
    "pit.note": "These captures are context and are not part of the model number.",
    "pit.credit_qb": "Projected QB from the nflverse depth chart.",
    "pit.credit_wx": (
        'Forecast from <a href="https://open-meteo.com/" rel="noopener">Open-Meteo</a>, '
        'licensed under <a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener">'
        "CC BY 4.0</a>. Units are converted for display (°C, km/h)."
    ),
    "chart.line": "nflverse {v}",
    "chart.wins": "{team} wins",
    "chart.points": "total points",
    "chart.margin_aria": "Distribution of the simulated margin (home minus away)",
    "chart.total_aria": "Distribution of the simulated total points",
    "why_qb": "The biggest factor: {team} start a different quarterback than in their last game.",
    "why_rest": "The biggest factor: {team} come in with {n} days of rest and their opponent with {m}.",
    "why_trip": "The biggest factor: {team} travel {km} km to visit {home}.",
    "why_wind": "The biggest factor: wind of {wind}, which cuts down the passing game.",
    "why_home": "A close game: home-field advantage tilts the pick towards {team}.",
    "why_away_close": "A close game: {team} are slightly better, even on the road.",
    "why_form": "The biggest factor: recent form. The model sees {team} clearly ahead of {other}.",
    "why_v1": (
        "Biggest unit mismatch: {off} {unit} offense (#{off_rank}) vs {dfn} {unit} defense "
        "(#{def_rank}). The largest share of the model margin comes from {comp}."
    ),
    "why_v1_qb": (
        "Starting QB change for {qb_teams}. Biggest unit mismatch: {off} {unit} offense "
        "(#{off_rank}) vs {dfn} {unit} defense (#{def_rank}); largest margin share from {comp}."
    ),
    "unit_pass": "pass",
    "unit_rush": "rush",
    "comp_short_elo": "Elo",
    "comp_short_kf": "Kalman",
    "comp_short_lgbm": "LightGBM",
    "game.matchups_h": "Matchups to watch",
    "game.m_col_unit": "Matchup",
    "game.m_col_off": "Offense (EPA/play)",
    "game.m_col_def": "Defense allowed",
    "game.m_row": "{unit}: {off} vs {dfn}",
    "game.m_rank_val": "#{rank} ({val})",
    "game.m_note": (
        "Opponent-adjusted EPA per play on offense (higher is better) and opponent-adjusted EPA "
        "allowed per play on defense (lower is better), with pre-game league ranks 1 to 32 "
        "(alphabetical tie-breaking). The head-to-head edge adds the two printed values: a "
        "descriptive reading, not a causal effect or a margin prediction."
    ),
    "game.m_early_h": "Early season",
    "game.m_early_note": (
        "Early season (week {week}): pre-game ratings combine limited recent plays with heavy "
        "prior shrinkage toward the league average."
    ),
    "game.qb_h": "Quarterbacks (EPA per dropback)",
    "game.qb_row": "{team}",
    "game.qb_val": "{epa} EPA/dropback ({db} decayed dropbacks)",
    "game.qb_note": (
        "Time-decayed EPA per dropback for the scheduled starter (pre-game nflverse play-by-play, "
        "not opponent-adjusted)."
    ),
    "mu.h": "Head to head",
    "mu.block": "{off} offense against {dfn} defense",
    "mu.col_metric": "Metric",
    "mu.col_off": "{team} offense",
    "mu.col_def": "{team} defense",
    "mu.col_edge": "Edge",
    "mu.m_pass": "Pass EPA per play (def.: allowed)",
    "mu.m_rush": "Rush EPA per play (def.: allowed)",
    "mu.m_sr": "Success rate (def.: allowed)",
    "mu.m_rating": "Kalman rating in points (def.: allowed)",
    "mu.val_games": "{v} (n={n} games)",
    "mu.val_db": "{v} (n={n} dropbacks)",
    "mu.edge_val": "{team} +{v}",
    "mu.even": "even",
    "mu.qb_h": "Starting quarterback: EPA per dropback",
    "mu.qb_col_team": "{team} (away)",
    "mu.qb_col_team_home": "{team} (home)",
    "mu.qb_edge_label": "Edge",
    "mu.note": (
        "Only data from weeks before week {week}, from nflverse. Pass and rush EPA, and success "
        "rate when present, already come shrunk with DecayedMean toward the league mean (0); "
        "k = {kp} pass plays, {kr} rush plays, {ks} success-rate plays and {kq} QB dropbacks "
        "(plays/dropbacks, not games). Offense and defense ratings are Kalman filter ratings, "
        "not DecayedMean."
    ),
    "mu.note_n": (
        "Team n is prior {season} games already played (play-level effective weights are not "
        "serialized in the snapshot); QB n is decayed effective dropbacks. The edge adds the "
        "two printed values."
    ),
    "mu.sr_gap": "Success rate is not stored in the frozen pick yet, so the row is left out (n/a).",
    "mu.unavailable": "This pick did not store pre-game data for the head to head.",
    "mu.epa_cue": "EPA bars start at 0.00 (NFL average). To the right (+) favours the offense; to the left (−) favours the defense (for EPA allowed, a negative value is better).",
    "mu.calc_h": "How these numbers were built",
    "mu2.h": "Rates from earlier weeks",
    "mu2.lede": (
        "Descriptive figures from weeks 1 to {through} of this season, before week {week}. "
        "The offense column is what that offense produced or allowed; the defense column is "
        "what that defense generated or allowed."
    ),
    "mu2.disclaimer": (
        "These rates are historical context. "
        "<strong>They do not enter the model's win probability or margin.</strong>"
    ),
    "mu2.col_off": "{team} off.",
    "mu2.col_def": "{team} def.",
    "mu2.m_sack": "Sack rate (offense: taken; defense: generated)",
    "mu2.m_qb_hit": "QB-hit rate (offense: taken; defense: generated)",
    "mu2.m_explosive": "Explosive-play rate (pass of 20+ yards or rush of 10+)",
    "mu2.m_third": "Third-down conversion",
    "mu2.m_rz_td": "Red-zone trip touchdown rate",
    "mu2.league_avg": "League avg",
    "mu2.scale_note": "Each row runs from 0 to the larger of its fixed floor and the largest value shown; the vertical tick is the league average over prior games.",
    "mu2.pace_h": "Pace",
    "mu2.m_pace": "Scrimmage plays per game",
    "mu2.m_neutral": "Neutral-situation plays per game",
    "mu2.n_games": "Prior games used",
    "mu2.how_h": "How to read these rates",
    "mu2.how_body": (
        "Sack and QB-hit rates use dropbacks. An explosive play is a pass of 20 or more yards, "
        "or a rush of 10 or more. Third down uses the play-by-play conversion flags. A red-zone "
        "trip reaches the opponent 20-yard line and counts as a touchdown when the drive ends "
        "in one. Neutral pace uses scrimmage plays with win probability between 0.20 and 0.80 "
        "in the first three quarters. For sacks and QB hits, a lower offensive value (taken) and "
        "a lower defensive value (generated) favour the offense. For explosive plays, third-down "
        "conversion, and red-zone touchdowns, a higher offensive value (produced) and a higher "
        "defensive value (allowed) favour the offense."
    ),
    "mu2.credit": (
        'Data from <a href="https://github.com/nflverse" rel="noopener">nflverse</a> aggregated '
        "by team and week to compute descriptive historical rates, licensed under "
        '<a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener">CC BY 4.0</a>. '
        "Only completed prior weeks are used."
    ),
    "game.absences_cutoff": (
        "Contextual diagnostic from nflverse (cutoff {when}); not included in any probability or margin."
    ),
    "game.tech_stack_h": "Exact headline stack aggregation (no-market stack)",
    "game.tech_stack_col_pw": "Logit weight",
    "game.tech_stack_col_lc": "Logit term",
    "game.tech_stack_col_mw": "Margin weight",
    "game.tech_stack_col_mc": "Margin term",
    "game.tech_stack_bias": "Logit bias (Platt)",
    "game.tech_stack_note": (
        "Headline win probability = sigmoid(sum of logit terms + bias). Headline margin = sum of "
        "margin terms (home minus away)."
    ),
    "game.tech_lgbm_h": "LightGBM TreeSHAP attributions (LightGBM component only)",
    "game.tech_lgbm_col_grp": "Feature group",
    "game.tech_lgbm_col_val": "LightGBM margin term",
    "game.tech_lgbm_base": "LightGBM base margin",
    "game.tech_lgbm_pred": "LightGBM predicted margin",
    "game.tech_lgbm_note": (
        "Exact TreeSHAP decomposition of the no-market LightGBM component (home minus away). It "
        "does not explain the complete stack and does not redistribute Kalman or Elo weights."
    ),
    "grp_pass_game": "Passing game (pass EPA)",
    "grp_rush_game": "Rushing game (rush EPA)",
    "grp_efficiency": "Success rate",
    "grp_qb": "Quarterback (EPA/dropback and changes)",
    "grp_team_strength": "Prior team strength (Kalman and Elo)",
    "grp_situational": "Situational (rest, travel, venue, weather)",
    "game.tech_kf_h": "Exact Kalman decomposition (Kalman component only)",
    "game.tech_kf_hfa": "Kalman home-field advantage",
    "game.tech_kf_h_vs_a": "{home} offense + {away} defense allowed",
    "game.tech_kf_a_vs_h": "Minus ({away} offense + {home} defense allowed)",
    "game.tech_kf_total": "Kalman margin (home minus away)",
    "game.tech_elo_h": "Exact Elo decomposition (Elo component only)",
    "game.tech_elo_team": "Rating gap ({home} {hr} vs {away} {ar})",
    "game.tech_elo_hfa": "Elo home-field advantage",
    "game.tech_elo_total": "Elo margin (home minus away)",
    "comp_ensemble_model_only": "Model only (no market)",
    "comp_elo": "Elo with margin of victory",
    "comp_kf": "Kalman (dynamic strength)",
    "comp_lgbm": "LightGBM without market",
    "comp_market": "Market (historical closing, margin removed)",
    "comp_lgbm_mkt": "LightGBM on top of the market",
    "comp_ensemble": "Model blended with the market",
    "model_market": "Market (closing)",
    "model_elo": "Elo (margin of victory)",
    "model_kf": "Kalman (dynamic strength)",
    "model_lgbm": "LightGBM (no market)",
    "model_lgbm_mkt": "LightGBM (residual on the market)",
    "model_sim": "Simulator (Kalman parameters)",
    "model_ens": "Model blended with the market",
    "hist.title": "Record",
    "hist.lede": "Picks saved before kickoff: what we said before each game and what happened, with nothing changed afterwards.",
    "hist.read_aria": "Record summary",
    "hist.read_hits": "picks correct",
    "hist.read_pct": "accuracy",
    "hist.rule_h": "How picks are saved",
    "hist.rule_1": (
        "Every pick is saved in the repository before kickoff and never edited. Only games with a "
        "pick saved before they started are graded."
    ),
    "hist.rule_2": (
        "From week 11 of 2026 the official pick is the model on its own, with no market blending. "
        "Picks saved before a change stay as they were and are marked in the table."
    ),
    "hist.rule_3": (
        "The model alone, the blend with the market and the market are graded on the same games, "
        "so they compare fairly."
    ),
    "hist.rule_4": (
        "Weeks 11 and 12 were published on 17 November with the blend and saved again on "
        "18 November with the model alone, before any game was played."
    ),
    "hist.results_h": "Results",
    "hist.col_source": "Source",
    "hist.col_hits": "Correct",
    "hist.col_pct": "Accuracy",
    "hist.src_official": "Official pick (the headline at the time)",
    "hist.src_model_only": "Model alone, no market",
    "hist.src_ensemble": "Model blended with the market",
    "hist.src_market": "Market (at prediction time)",
    "hist.kind_model_only": "model alone",
    "hist.kind_ensemble": "blend with the market (earlier)",
    "hist.chart_aria": "Running accuracy of the official pick and the market",
    "hist.series_official": "Official pick",
    "hist.series_market": "Market",
    "hist.chart_note": "Running share of correct picks, game by game. With few games the line jumps a lot.",
    "hist.games_h": "Game by game",
    "hist.col_date": "Date",
    "hist.col_game": "Game",
    "hist.col_pick": "Pick",
    "hist.col_p": "Probability",
    "hist.col_final": "Final",
    "hist.col_ok": "Result",
    "hist.col_kind": "Pick type",
    "hist.empty": "No finished games with a saved pick yet. They will appear here the day after each game.",
    "hist.saved_h": "Saved picks",
    "hist.saved_lede": (
        'Every week. "First save" is the earliest publication before the first kickoff. '
        '"Grading" is the time of the results file, and it is not the pick time.'
    ),
    "hist.col_week": "Week",
    "hist.col_saved": "First save",
    "hist.col_first": "First kickoff",
    "hist.col_n": "Games",
    "hist.col_headline": "Headline number",
    "hist.week_n": "Week {week}, {season}",
    "hist.official_h": "2026 official record",
    "hist.scope": "Only picks saved before kickoff and graded against the real 2026 result count. The 2018-2025 backtests do not enter any figure on this page.",
    "hist.cov_note": "The market covered {m} of {n} games. Its hit rate is computed over those {m}, not over the {n}.",
    "hist.market_note": (
        "The market in this record is the nflverse line saved with the pick, before the game. "
        "It is not the pre-game consensus on the week page. They are different sources; a "
        "difference between them is not a data error."
    ),
    "hist.weekly_h": "Weekly summary",
    "hist.w_games": "Games",
    "hist.w_acc": "Model accuracy",
    "hist.w_ll": "Model-alone log loss",
    "hist.w_mll": "Market log loss",
    "hist.w_gap": "Log loss difference",
    "hist.w_band": "Top-3 band hit",
    "hist.w_total": "2026 total",
    "hist.w_with_mkt": "{n} ({m} with market)",
    "hist.w_band_v": "{hits}/{n} ({pct}; n = {n})",
    "hist.weekly_note": "Lower log loss is better. The model alone and the market are compared over the same games; a negative difference means the model scored better. Picks saved before margin bands existed show n/a.",
    "hist.band_note": "The top-3 band hit rate is computed over n = {n} games that have a margin band, not over every official pick.",
    "hist.cal_h": "Reliability of the probabilities",
    "hist.cal_lede": "Each graded game falls in a bin by the probability the model gave its pick. That probability is compared with how often the pick won.",
    "hist.cal_aria": "Predicted probability and observed rate by bin",
    "hist.cal_bin": "Pick probability",
    "hist.cal_n": "Games",
    "hist.cal_pred": "Predicted",
    "hist.cal_obs": "Observed",
    "hist.cal_bars": "Predicted (line) and observed (bar)",
    "hist.cal_bin_v": "{lo} to {hi}%",
    "hist.cal_small": "Few games",
    "hist.cal_caveat": "Small sample: {n} graded games in total and up to {top} in the fullest bin. A bin with fewer than {min} games supports no conclusion; the differences in this table are noise until the sample grows.",
    "hist.ledger_h": "Full pick ledger",
    "hist.ledger_lede": (
        'Every graded 2026 game. "First save" is the earliest publication of the pick before '
        'kickoff. "Grading" is when the result was written and does not replace that time. '
        "The market is the probability of the line saved with the pick, on the same team."
    ),
    "hist.col_frozen": "First save (UTC)",
    "hist.col_graded": "Grading (UTC)",
    "hist.col_model": "Model",
    "hist.col_mkt": "Market",
    "hist.col_ll": "Log loss",
    "hist.col_band": "Margin band",
    "hist.band_rank": "Rank {r}",
    "hist.band_out": "Outside top 3",
    "hist.backtest_h": "Historical walk-forward backtest (2018-2025, non-official)",
    "hist.backtest_body": "That backtest is kept apart from this record and adds to no figure above.",
    "hist.backtest_link": "See the method",
    "proof.aria": "2026 official record",
    "proof.ll_label": "2026 log loss, model alone",
    "proof.ll_sub": "Market {mkt}. Difference {gap}, lower is better. {n} graded games.",
    "proof.rec_label": "Official pick record, hits and misses",
    "proof.rec_sub": "{pct} accuracy over {n} games. Market: {mok}-{mlost} over {mn} games ({mpct}).",
    "proof.snap_label": "Latest saved snapshot, week",
    "proof.snap_sub": "Saved {utc}. File with SHA-256 in MANIFEST.json: {sha}.",
    "proof.snap_sub_nosha": "Saved {utc}.",
    "proof.snap_scope": "The SHA-256 proves file integrity, not an attestation.",
    "proof.link_hist": "Full track record",
    "proof.link_verify": "How to verify",
    "proof.more": "About the SHA-256 digest",
    "metrics.lower_better": "lower = better",
    "metrics.how": "? How to read these metrics",
    "metrics.how_body": (
        "Log loss and Brier score probability error: a lower value is better. "
        "EPA per play is read against 0.00, the NFL average. The spread is the market "
        "handicap line, distinct from the model's predicted margin. The consensus is "
        "the aggregated probability with the margin removed, taken when the pick was saved."
    ),
    "metrics.gloss_link": "Method glossary",
    "game.ens_margin_label": "Market-derived spread (not an independent model margin)",
    "game.ens_margin_note": "Kept as stored in the snapshot, for transparency. The model's own margin is the headline one above.",
    "calib.x": "Predicted probability (%)",
    "calib.y": "Observed frequency (%)",
    "calib.aria": "Calibration of the model on its own (no market)",
    "table.hint": "Swipe the table sideways to see all columns.",
    "empty.title": "No week yet",
    "empty.h1": "No week yet",
    "empty.lede": "No predictions have been published yet. They are generated every Tuesday morning.",
    "notfound.title": "Page not found",
    "notfound.h": "Page not found",
    "notfound.lede": "That address is not on the site.",
    "notfound.home": "English home",
    "method.title": "Method",
    "method.lede": "Which number we show, where it comes from, how it is measured and, above all, what we cannot do yet.",
    "method.number_h": "The number we show",
    "method.number_1": (
        "The headline prediction is our <b>model on its own</b>: it sees team and game statistics "
        "but not the odds. The market sits next to it as a reference and to show where we "
        "disagree."
    ),
    "method.number_2": (
        "This has a cost and we say so: in the record, the model alone is less accurate and less "
        'well calibrated than the market. A blend of the two (the "ensemble" we showed before) '
        "ties with the market, it does not beat it. We keep saving the blend for comparison."
    ),
    "method.col_source": "Source",
    "method.col_acc": "Accuracy",
    "method.col_brier": "Brier",
    "method.col_ll": "Log loss",
    "method.col_mae": "Mean margin error",
    "method.col_ats": "Against the spread",
    "method.number_table_note": (
        "{n} decided regular-season games from {a} to {b} ({played} played, {ties} ties excluded "
        "from probabilistic scoring), week by week using earlier games only. Brier and log loss: "
        "lower is better."
    ),
    "method.how_h": "How it is computed",
    "method.how_1": (
        'We start from the public data of <a href="https://github.com/nflverse">nflverse</a> '
        "(schedules, play by play, injury reports). Each team has attack and defence ratings from "
        "EPA (expected points added per play) in passing and rushing, adjusted for opponent "
        "quality, with decaying memory and regression to the mean between seasons. Everything is "
        "computed from what was known before the game. Three models run on those ratings:"
    ),
    "method.how_kf": "<b>Kalman:</b> each team's offensive and defensive strength changes week to week, with explicit uncertainty.",
    "method.how_lgbm": "<b>LightGBM:</b> small trees using rest, travel, QB, weather and ratings.",
    "method.how_elo": "<b>Elo</b> with margin of victory.",
    "method.weather_2026": "In 2026 the weather columns use default values.",
    "method.how_stack": (
        "An ensemble combines them into a probability, a margin and a total, with weights refitted "
        "every week using earlier predictions only."
    ),
    "method.how_points": (
        "A possession simulator turns each team's expected points into 20,000 simulated games. "
        "The 80% range (the lowest 10% and the highest 10% of outcomes are dropped) and the "
        "example score come from there. The range is wide because football is: two even teams "
        "often produce margins from −14 to +14."
    ),
    "method.market_h": "The market and sportsbooks",
    "method.market_1": (
        '"Market" is the probability implied by the consensus of the sportsbooks returned by '
        "The Odds API (Europe, the UK and the US regions, with some betting exchanges), with the "
        "bookmaker's margin removed (Shin's method). When there are no odds yet, it is the pre-game "
        "nflverse line (in the 2018-2025 historical backtest it is the nflverse closing line)."
    ),
    "method.market_2": (
        "We do not show prices from individual sportsbooks: the API returns operators from other "
        "countries (France, the UK, Sweden, the US) and betting exchanges, and we cannot guarantee "
        "they are the ones a Spanish-licensed operator offers. So only the consensus is shown, and "
        "we compute no expected value and do not recommend bets."
    ),
    "method.market_3": "The difference from the market uses the percentages as you read them: 68% minus 66% is 2 points.",
    "method.why_h": 'The "why" sentence',
    "method.why_1": (
        "In new v1 snapshots, each game page has two separate levels. Visible by default are the "
        "descriptive unit-vs-unit matchups (opponent-adjusted EPA per play on offense and "
        "opponent-adjusted EPA allowed per play on defense, with pre-game ranks 1 to 32 and "
        "alphabetical tie-breaking) and decayed quarterback EPA per dropback (not "
        "opponent-adjusted). The combined indicator (offense EPA plus defense EPA allowed) is "
        "strictly descriptive, not a causal effect or a predicted margin contribution. Early in "
        "each season, ratings carry heavy prior shrinkage toward the league mean."
    ),
    "method.why_2": (
        "Inside technical detail, four layers stay strictly separate without merging distinct "
        "models: (1) the exact headline stack aggregation (logit weights and bias for win "
        "probability; NNLS margin weights over Elo, Kalman and LightGBM), (2) exact LightGBM "
        "TreeSHAP feature-group attributions (LightGBM component only, never the full stack), "
        "(3) Kalman's exact additive margin decomposition (home-field advantage plus home offense "
        "vs away defense minus away offense vs home defense), and (4) Elo's exact additive margin "
        "decomposition (rating gap plus Elo home-field advantage). Frozen v0 snapshots written "
        "before this change keep the earlier input-rule summary."
    ),
    "method.market_4": (
        "A yellow bar marks gaps of {n} percentage points or more between printed probabilities. "
        "In the 2018-2025 record ({n_total} decided games), that occurred in {n_games} games "
        "({share}): the model was right {model_acc} of the time (2-week block 95% CI: "
        "{model_lo} to {model_hi}; log loss {model_ll}) against {market_acc} for the closing "
        "market ({market_lo} to {market_hi}; log loss {market_ll}; accuracy gap {gap} points, "
        "95% CI {gap_lo} to {gap_hi}). It flags a reading gap, not a profitable edge."
    ),
    "method.inj_h": "Injuries",
    "method.inj_1": (
        "Notable absences (Out or Doubtful on the official report) are shown as context with the "
        "player's approximate value, in points of margin per game over a replacement. They do not "
        "change any forecast figure."
    ),
    "method.inj_2": (
        "We tested it over 2018 to 2025 with strict validation: the improvement was small and not "
        "significant at 95%, so it stays out of the forecast. The market already prices absences in."
    ),
    "method.hist_h": "Historical results",
    "method.hist_1": "Week-by-week simulation from {a} to {b}: {n} decided games ({played} regular-season games played, {ties} ties excluded from probabilistic scoring). Nothing from the future gets in.",
    "method.hist_note": (
        '"Against the spread" is how often the side the model prefers covers the closing line; '
        "with −110 juice you need 52.4% to break even."
    ),
    "method.season_h": "By season",
    "method.col_season": "Season",
    "method.col_season_mo": "Model only (acc / LL)",
    "method.col_season_ens": "Blend (acc / LL)",
    "method.col_season_mkt": "Market (acc / LL)",
    "method.season_note": "Each cell shows accuracy and log loss on the same decided games of that season.",
    "method.calib_h": "Calibration",
    "method.calib_1": "When we say 70%, does the team win 70% of the time? Each dot is a probability bucket; its size shows how many games it holds. On the dotted diagonal calibration would be perfect.",
    "method.calib_2": "The extreme buckets hold few games and move a lot by chance.",
    "method.verdict": (
        "Do we beat the closing line? No. The model alone has a log loss of {mo} against {mkt} "
        "for the closing line (clearly behind across 1-, 2- and 4-week blocks). The blend ({ens}) "
        "shows no robust edge over the closing line either."
    ),
    "method.verdict_bt": (
        "Do we beat the closing line? No. The blend has a log loss of {ens} against {mkt} for the "
        "closing line: no demonstrated edge over the market."
    ),
    "method.limits_h": "Limits",
    "method.limit_1": "A realistic target is 65 to 70% straight-up accuracy. Nobody with a public method is near 90%; whoever promises it is usually using future data without noticing.",
    "method.limit_2": "We have no demonstrated edge over the market. Beating it takes information it lacks, proven out of sample.",
    "method.limit_3": "The starting QB of future games is the one expected on the schedule. Absences are only known from the week's report.",
    "method.limit_4": "The simulator counts possessions, not plays: it does not model safeties, defensive touchdowns, the clock, in-game injuries or weather.",
    "method.limit_5": "Few seasons have play-by-play data (since 2015): tree models overfit easily.",
    "method.gloss_h": "Glossary",
    "method.gloss_spread_t": "Spread",
    "method.gloss_spread": (
        "The market handicap line in points. It is not the model's predicted margin: "
        "the headline margin is the difference of expected points, always in the favourite's favour."
    ),
    "method.gloss_epa_t": "EPA",
    "method.gloss_epa": (
        "Estimated points added per play versus the prior down-and-distance state. "
        "0.00 is the NFL average. It is not raw scoreboard points and not causal proof."
    ),
    "method.gloss_brier_t": "Brier",
    "method.gloss_brier": (
        "Mean squared error of probabilities versus binary outcomes. Lower is better."
    ),
    "method.gloss_ll_t": "Log loss",
    "method.gloss_ll": (
        "A probability accuracy score that penalizes overconfident misses heavily. "
        "Lower is better. It is not the win percentage."
    ),
    "method.gloss_cons_t": "Consensus",
    "method.gloss_cons": (
        "The vig-removed aggregated sportsbook probability at freeze time. "
        "It is distinct from the nflverse schedule line saved with the pick."
    ),
    "method.gloss_ens_t": "Ensemble",
    "method.gloss_ens": "A combination of several models with weights learned from earlier predictions.",
    "method.gloss_sim_t": "Simulations",
    "method.gloss_sim": "20,000 possession-by-possession games simulated for every real game.",
    "method.gloss_pp_t": "Points of probability",
    "method.gloss_pp": "The difference between two percentages: from 66% to 68% is 2 points.",
    "method.gloss_shin_t": "Margin removed",
    "method.gloss_shin": "Odds carry a bookmaker fee; it is taken out so the probabilities add up to 100%.",
    "method.privacy_h": "Privacy and analytics",
    "method.privacy_off": (
        "External analytics is disabled in this build: the page loads no third-party scripts, "
        "makes no outbound network requests (CSP connect-src 'none'), and sets no tracking "
        "cookies."
    ),
    "method.privacy_on": (
        "Opt-in GoatCounter measurement is enabled in this build (code {code}). When a page "
        "loads, your browser sends a request to gc.zgo.at and {code}.goatcounter.com with the "
        "page path, referrer, user agent, viewport size and IP address, which GoatCounter uses "
        "transiently to compute a daily session hash without setting cookies."
    ),
    "method.privacy_law": (
        "Using no cookies does not mean zero privacy or data-protection obligations (such as "
        "under the GDPR): when external analytics is enabled, the browser transmits request "
        "metadata to a third-party processor, and the site operator remains responsible for "
        "transparency notices and legal-basis assessment before turning it on."
    ),
    "method.cl_h": "Model changelog and rejected ideas",
    "method.cl_intro": (
        "A change enters production only when it lowers model-only log loss versus its "
        "reference with the 95% confidence interval strictly below zero (and Holm-Bonferroni "
        "adjustment across multi-arm tests). Everything else is documented as rejected."
    ),
    "method.cl_m1": (
        "<b>Adopted baseline (2015 to 2025):</b> closed seasons pinned by digest, with model "
        "only at 0.6337 log loss (Brier 0.2213), blended ensemble at 0.6111 (0.2116), and "
        "closing market at 0.6097 (0.2111) across 2,133 decided games."
    ),
    "method.cl_m2": (
        "<b>Ledger and verification:</b> immutable pre-kickoff snapshots with SHA-256 digests, "
        "Sigstore attestations, the 2026 live record strip, Playoffs projection (10,000 "
        "simulations without odds), and a static RSS feed."
    ),
    "method.cl_m3": (
        "<b>Visual context and pre-game archive:</b> automated starting QB and weather "
        "forecast capture (Open-Meteo, CC BY 4.0) plus a matchup card with five CC BY 4.0 "
        "data families lagged by one week."
    ),
    "method.cl_summary": "View evaluated and rejected hypotheses (NO-GO)",
    "method.cl_col_cand": "Candidate",
    "method.cl_col_delta": "Δ LL (95% CI)",
    "method.cl_col_res": "Status",
    "method.cl_r_inj": "Injuries (with minus without)",
    "method.cl_r_inj_d": "−0.0028 [−0.0056, +0.0000]",
    "method.cl_r_inj_s": "Unwired (touches zero)",
    "method.cl_r_cap1": "Weights sum ≤ 1 (mo_cap1)",
    "method.cl_r_cap1_d": "−0.0007 [−0.00190, +0.00052]",
    "method.cl_r_cap1_s": "Unwired (E3 excluded)",
    "method.cl_r_pbp": "Play-by-play simulator",
    "method.cl_r_pbp_d": "+0.0130 [+0.0046, +0.0214]",
    "method.cl_r_pbp_s": "Rejected (worse)",
    "method.cl_r_e2": "Stern-normal margin (E2)",
    "method.cl_r_e2_d": "−0.0005 [−0.0034, +0.0023]",
    "method.cl_r_e2_s": "FAIL (prior vintage)",
    "method.cl_r_p31": "QB valuation (P3.1, arm C)",
    "method.cl_r_p31_d": "−0.0002 [−0.0009, +0.0005]",
    "method.cl_r_p31_s": "NO-GO (Holm p = 1.0000)",
    "method.cl_r_p32": "Redundant unit family (P3.2)",
    "method.cl_r_p32_d": "Spearman [−0.032, +0.009]",
    "method.cl_r_p32_s": "NO-GO (audit)",
    "method.cl_r_wa": "Weather drop temp/wind (arm_a)",
    "method.cl_r_wa_d": "+0.0002 [−0.0003, +0.0008]",
    "method.cl_r_wa_s": "NO-GO (provisional)",
    "method.cl_r_wb": "Weather 58\u202fF / 7\u202fmph fill (arm_b)",
    "method.cl_r_wb_d": "+0.0005 [+0.0001, +0.0008]",
    "method.cl_r_wb_s": "NO-GO (provisional)",
    "method.cl_r_p32b": "PBP rates (P3.2b) and CC BY-SA data",
    "method.cl_r_p32b_d": "CIs cross zero",
    "method.cl_r_p32b_s": "NO-GO model (display only)",
    "method.cl_note": (
        "Evaluated on 2,133 decided games from 2018 to 2025 (2,119 for the play-by-play "
        "simulator) with a 2-week block bootstrap. E2 and P3.1 audits stay immutable under "
        "the prior data vintage. Rest and travel (P3.3) were also dropped in the error "
        "decomposition."
    ),
    "method.footer": 'All the code and output data are at <a href="{repo}">{repo}</a> under the MIT license.',
    # Open Graph and SEO metadata
    "og.tagline": "Model on its own, no market. Picks saved before kickoff.",
    "og.home_title": "NFL predictions",
    "og.home_sub": "Week {week}, {season} season",
    "og.home_empty": "No week published yet",
    "og.week_title": "Week {week}",
    "og.week_sub": "{season} NFL season",
    "og.games_label": "games",
    "og.flags_label": "gaps >= {n} pts",
    "og.featured_label": "FEATURED GAMES",
    "og.alt_home": "ensemblitz: current week NFL predictions",
    "og.alt_week": "ensemblitz: Week {week} NFL predictions, {season} season",
    "og.alt_game": "ensemblitz: {away} at {home}, Week {week}, {season}",
    "og.alt_history": "ensemblitz: record of picks saved before kickoff",
    "og.alt_method": "ensemblitz: method, backtest and limits",
    "feed.title": "ensemblitz: NFL predictions",
    "feed.description": (
        "Published NFL weeks, with the number of games and the hit count once the week has "
        "been played."
    ),
    "feed.item_title": "Week {week} ({season}): {n} games",
    "feed.item_desc": (
        "Published predictions for week {week} of {season}: {n} games. "
        "The week page has the detail."
    ),
    "feed.item_title_partial": "Week {week} ({season}): {played} of {n} games played",
    "feed.item_desc_partial": (
        "Week {week} of {season}: {n} published games, {played} already played, "
        "{ok} model hits in {graded} decided games."
    ),
    "feed.item_title_tied": "Week {week} ({season}): {ok} of {graded} decided games correct",
    "feed.item_desc_tied": (
        "Result for week {week} of {season}: {n} games played, ties: {ties}. "
        "The model called {ok} of {graded} decided games correctly."
    ),
    "feed.item_title_graded": "Week {week} ({season}): {ok} of {n} correct",
    "feed.item_desc_graded": (
        "Result for week {week} of {season}: the model called {ok} of {n} games correctly."
    ),
    "og.desc_week": (
        "Week {week} ({season}) NFL predictions: model-only win probabilities, expected points, "
        "margin and total."
    ),
    "og.desc_history": (
        "Public record of NFL picks saved before kickoff and never edited afterwards."
    ),
    "og.desc_method": (
        "How ensemblitz computes its NFL predictions, 2018-2025 historical results, calibration "
        "and limits."
    ),
    "privacy.h": "Privacy",
    "privacy.storage": (
        "This site sets no tracking cookies. It only stores up to three preferences in your "
        "browser's local storage (<code>localStorage</code>): <code>ens-theme</code> (light or "
        "dark theme), <code>ens-lang</code> (Spanish or English language) and "
        "<code>ens-team</code> (your followed NFL team). Those values stay on your device, are "
        "never sent to any server, and can be cleared at any time in your browser settings."
    ),
    "privacy.hosting": (
        "Using zero cookies does not mean zero privacy obligations or considerations. The static "
        "pages are hosted on GitHub Pages, which as hosting infrastructure may process standard "
        "HTTP request metadata (such as IP address or user agent) under GitHub's privacy "
        "statement. The SHA-256 checker on the verification page hashes the chosen file strictly "
        "inside your browser without uploading it to any server."
    ),
    "verify.title": "Verify",
    "verify.description": (
        "Check the SHA-256 digest of any published snapshot against predictions/MANIFEST.json "
        "and verify GitHub attestations from the command line."
    ),
    "verify.lede": (
        "Every week is published as an immutable JSON snapshot indexed in "
        "predictions/MANIFEST.json. Compute a SHA-256 digest in the browser or in a terminal, "
        "and check provenance with GitHub CLI."
    ),
    "verify.read_aria": "Verification summary",
    "verify.read_count": "artifacts indexed in MANIFEST.json",
    "verify.scope_h": "What each check proves",
    "verify.scope_browser": (
        "<b>In the browser (SHA-256 only):</b> this page computes only the SHA-256 digest of the "
        "file you pick and compares it against the embedded copy of "
        "<code>predictions/MANIFEST.json</code>. <b>It does not verify Sigstore signatures or "
        "GitHub attestations in the browser.</b>"
    ),
    "verify.scope_attest": (
        "<b>With <code>gh attestation verify</code> (integrity and provenance):</b> GitHub "
        "attestations and SHA-256 digests prove artifact integrity and workflow provenance (that "
        "the file was generated by the repository workflow and left unaltered afterward). "
        "<b>They do not prove statistical correctness, model validity, or predictive edge.</b>"
    ),
    "verify.checker_h": "Local SHA-256 checker",
    "verify.checker_lede": (
        "Pick a <code>.json</code> snapshot downloaded from the repository. Hashing runs locally "
        "on your device using the Web Crypto API (<code>crypto.subtle.digest</code>) with zero "
        "network requests."
    ),
    "verify.file_label": "Select prediction JSON file",
    "verify.noscript": (
        "Enable JavaScript to compute SHA-256 in the browser, or use the command-line "
        "instructions below."
    ),
    "verify.idle": "Choose a JSON file to compute its SHA-256 and compare it against predictions/MANIFEST.json.",
    "verify.status_match": "Matches MANIFEST.json",
    "verify.status_mismatch": "Not found in MANIFEST.json",
    "verify.status_error": "Could not compute SHA-256",
    "verify.status_unsupported": "Web Crypto API (crypto.subtle) is not available in this browser context.",
    "verify.res_file": "File",
    "verify.res_sha": "Computed SHA-256",
    "verify.res_paths": "Matching path",
    "verify.res_match_note": (
        "SHA-256 digest matches the entry recorded in predictions/MANIFEST.json. This browser "
        "check does not verify Sigstore signatures; use gh attestation verify to check workflow "
        "provenance."
    ),
    "verify.res_mismatch_note": (
        "The computed SHA-256 does not match any artifact in the embedded copy of "
        "predictions/MANIFEST.json."
    ),
    "verify.cli_h": "Full command-line verification (gh attestation verify)",
    "verify.cli_lede": (
        "To verify cryptographic Sigstore signatures and GitHub Actions provenance, download the "
        "files and run the GitHub CLI on both the manifest and the specific snapshot:"
    ),
    "verify.cli_manifest_label": "1. Verify the manifest (predictions/MANIFEST.json):",
    "verify.cli_snapshot_label": "2. Verify an individual snapshot:",
    "verify.cli_note": "Full append-only ledger procedure in",
    "verify.hash_cli": "To recompute the SHA-256 digest of a downloaded snapshot:",
    "verify.manifest_h": "Snapshots indexed in predictions/MANIFEST.json",
    "verify.manifest_lede": "Complete index of published paths and SHA-256 digests in the repository.",
    "verify.col_path": "Artifact",
    "verify.col_sha": "SHA-256",
    "verify.col_link": "Repository",
    "verify.view_gh": "View on GitHub",
    "verify.empty": "No artifacts are indexed in predictions/MANIFEST.json yet.",
    # season projections and playoff leverage
    "nav.playoffs": "Playoffs",
    "po.title": "Season projections",
    "po.desc": (
        "Each NFL team's chance of making the playoffs, winning its division and earning the "
        "top seed, from 10,000 simulated seasons."
    ),
    "po.lede": (
        "How the regular season can end: playoffs, division title, the top seed (a first-round "
        "bye) and expected wins for all 32 teams."
    ),
    "po.read_aria": "Projection summary",
    "po.read_sims": "simulated seasons",
    "po.read_games": "games left to play",
    "po.read_week": "first week still to play",
    "po.empty": "There are no published picks for this season yet, so there is no projection.",
    "po.lt1": "<1%",
    "po.gt99": ">99%",
    "po.conf_AFC": "American Football Conference",
    "po.conf_NFC": "National Football Conference",
    "po.div_East": "East",
    "po.div_North": "North",
    "po.div_South": "South",
    "po.div_West": "West",
    "po.caption": (
        "{conf}: chance of making the playoffs, winning the division and getting the top "
        "seed, plus expected wins, ordered by playoff chance."
    ),
    "po.col_team": "Team",
    "po.col_record": "Record",
    "po.col_playoffs": "Makes playoffs",
    "po.col_division": "Wins division",
    "po.col_seed1": "Top seed",
    "po.col_wins": "Expected wins",
    "po.method_h": "How it is calculated",
    "po.method_1": "Each of the {games} games still to play is simulated {sims} times (seed {seed}).",
    "po.cov_through": "Results through week {through} are locked ({played} games with a result).",
    "po.cov_partial_one": (
        "Results through week {through} are locked, and so is 1 game already played in week "
        "{week} ({played} games with a result)."
    ),
    "po.cov_partial": (
        "Results through week {through} are locked, and so are {n} games already played in "
        "week {week} ({played} games with a result)."
    ),
    "po.cov_open_one": "1 game already played in week {week} has a result ({played} games with a result).",
    "po.cov_open": (
        "{n} games already played in week {week} have a result ({played} games with a result)."
    ),
    "po.cov_complete": "The regular season is complete: all {played} results are locked.",
    "po.method_2_frozen": (
        "Week {week} uses the picks saved {when}: the same model probability the week page "
        "shows. Later weeks are pre-freeze projections: they come from each team's Elo "
        "strength and home-field advantage, not from saved picks, and will change as results "
        "arrive."
    ),
    "po.method_2_open": (
        "There are no saved picks for week {week} yet. That week and the following ones are "
        "pre-freeze projections: they come from each team's Elo strength and home-field "
        "advantage, and will change as results arrive."
    ),
    "po.method_3": (
        "100% and 0% mean all {sims} simulated seasons agreed. Less than 1% and more than 99% "
        "mean at least one season differed."
    ),
    "po.method_4": (
        "Ties are broken by win percentage, head-to-head (or sweep in cross-division ties), "
        "division record, conference record, strength of victory and strength of schedule. "
        "This is not the full official NFL procedure: common games, net points and the final "
        "coin toss are replaced by a seeded random draw, and the procedure does not restart "
        "when one club drops out of a multi-team tie. Games still to play end in a win or a "
        "loss; ties are not simulated."
    ),
    "po.method_5": (
        "These are not picks: they are not graded and are recalculated on every publication. "
        "They do not use the market."
    ),
    "lev.title": "Games that move the playoff race",
    "lev.lede": (
        "The games this week whose result changes a team's playoff chances the most. The "
        "percentages come from the season projection, which uses this week's saved picks."
    ),
    "lev.side": (
        "{team}: {win} to make the playoffs with a win, {loss} with a loss (a swing of "
        "{swing} percentage points)."
    ),
    "lev.link": "See the full season projection",
    "po.lev_h": "What is at stake this week",
    "po.lev_lede": (
        "The 8 week {week} games that move simulated playoff odds the most. Each bar runs from "
        "if-loss (hollow circle) to if-win (filled dot); these are conditional simulations with "
        "approximate tiebreakers."
    ),
    "po.lev_loss": "If loss",
    "po.lev_win": "If win",
    "po.lev_side": "{loss} if loss, {win} if win (+{swing} pp)",
    "stakes.h": "Playoff context (week {week})",
    "stakes.low": "Out of contention",
    "stakes.race": "In the race",
    "stakes.high": "Playoff spot likely secured",
    "stakes.high_note": "seed or bye may still move",
    "stakes.note": (
        "Conditional simulation through week {week} with approximate tiebreakers. "
        "Not an official mathematical clinch or elimination determination."
    ),
    "stakes.link": "See playoff projection",
    "radar.h": "Model and market, game by game",
    "radar.lede": (
        "Each row is one game. The axis is the home team's win probability, from 0% to 100%. "
        "The hollow dot is the market; the filled dot is the model. Largest gap first."
    ),
    "radar.mkt": "Market",
    "radar.model": "Model",
    "radar.gap_h": "Gap",
    "radar.axis_note": (
        "Above 50% the home team is favoured; below 50% the away team is. The code on the "
        "right is the home team. The last figure is the subtraction of the two printed "
        "percentages."
    ),
    "radar.tip_model": "Model, home win {p}",
    "radar.tip_mkt": "Market, home win {p}",
    "radar.tip_gap": "Gap {d} points",
    "radar.row_aria": ("{away} at {home}: model {model} home win, market {mkt}, gap {d} points"),
    "shap.h": "Where the LightGBM margin comes from",
    "shap.lede": (
        "LightGBM component margin only, home minus away: positive pushes toward {home}, "
        "negative toward {away}. It is not the headline margin and not the market line."
    ),
    "shap.vs_headline": (
        "The LightGBM margin is {lgbm} points ({home} minus {away}). The printed headline "
        "margin is {headline}."
    ),
    "shap.news_note": (
        "A news adjustment is applied to the market-anchored blend. It is not part of this "
        "LightGBM breakdown or of the headline number."
    ),
    "shap.base": "LightGBM baseline",
    "shap.pred": "LightGBM prediction",
    "shap.round": "Rounding",
    "shap.base_desc": "LightGBM starting prediction value before adding feature contributions.",
    "shap.pred_desc": "Final LightGBM component margin, home minus away.",
    "shap.round_desc": "Leftover between the group sum and the predicted margin, from rounding.",
    "shap.extra_desc": "LightGBM feature group.",
    "shap.tip_delta": "Contribution {d} points",
    "shap.tip_cum": "Running margin {v}",
    "shap.fav_home": "Pushes toward {team}",
    "shap.fav_away": "Pushes toward {team}",
    "shap.read": (
        "Each bar starts at the previous total. Zero is marked. Positive favours {home}; "
        "negative favours {away}."
    ),
    "shap.residue": "The sum and the prediction differ by {v} because of rounding.",
    "shap.raw_h": "Exact figures in the technical detail",
    "shap.raw_note": (
        "The exact LightGBM and stack tables stay in the technical detail at the bottom of the page."
    ),
    "grp_desc_pass_game": "Contribution of the passing game, measured with pass EPA.",
    "grp_desc_rush_game": "Contribution of the rushing game, measured with rush EPA.",
    "grp_desc_efficiency": "Contribution of each team's success rate.",
    "grp_desc_qb": "Contribution of the quarterback: EPA per dropback and starter changes.",
    "grp_desc_team_strength": "Contribution of each team's prior strength, from Kalman and Elo.",
    "grp_desc_situational": "Contribution of rest, travel, venue, and weather.",
    "blend.h": "How Elo, Kalman, and LightGBM combine",
    "blend.lede": (
        "The no-market stack margin is the sum of three contributions. Each contribution is "
        "the component weight times that component's own margin, home minus away. The printed "
        "headline margin comes from the already rounded expected points."
    ),
    "blend.col_comp": "Component",
    "blend.col_weight": "Weight",
    "blend.col_contrib": "Contrib.",
    "blend.bar_note": (
        "The bars show relative magnitude among the three components, not percentages of the "
        "final margin."
    ),
    "blend.tip_contrib": "Margin contribution {d}",
    "blend.tip_weight": "Weight {w}",
    "blend.tip_sum": "Sum of contributions {v}",
    "blend.sum": "Sum of contributions: {v} ({home} minus {away}).",
    "blend.vs_printed": (
        "The printed headline margin is {printed}, taken from the already rounded expected "
        "points. The stack sum is {sum}."
    ),
    "blend.prob_note": (
        "The headline win probability uses a separate logit mix plus a bias. That arithmetic "
        "is in the technical detail."
    ),
}

STRINGS = {"es": ES, "en": EN}
