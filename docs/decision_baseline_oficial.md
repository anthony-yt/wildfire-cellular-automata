# Decisión: baseline oficial

**Decisión:** el baseline oficial es el de Gael (`notebooks/simulacion_baseline_madre_de_dios.ipynb`). El baseline de Anthony (grilla de 50 m, solo focos como verdad) no se sube. De ese trabajo se conserva solo la tabla de sensibilidad, en [`nota_sensibilidad_prob_base.md`](nota_sensibilidad_prob_base.md).

## Qué es el baseline

| Elemento | Valor | Dónde se verifica |
|---|---|---|
| Grilla | 100 × 100 celdas de 100 m (EPSG:32719) | `data/processed/madre_de_dios_metadata.json` |
| Referencia observada | 52 celdas = 52 ha | `data/processed/madre_de_dios_mascara_observada_metadata.json` |
| Horizonte | 96 pasos horarios, ignición en la celda (23, 81) | `src/calibration/madre_de_dios.py` (`cargar_escenario_mdd`) |
| Semillas | 10: 42, 101, 2024, 7, 99, 17, 31, 55, 73, 89 | `src/calibration/madre_de_dios.py`, línea 16 |
| Fórmulas | Fórmula base y PROPAGATOR | Celdas 9 y 10 del notebook |
| Parámetros | Valores por defecto de `normalizar_parametros` | `src/calibration/evaluador.py`, líneas 144 a 152 |

## Para cuestionar 1: ¿parámetros de la literatura o valores arbitrarios?

Hay de los dos tipos.

| Parámetro | Valor | Dónde se define | Origen |
|---|---|---|---|
| `prob_ignicion_base` | 0.30 | `evaluador.py`, `grid.py` | **Propio, sin fuente documentada.** `docs/calibracion/parametros_y_rangos.csv` lo marca como "origen POR CONFIRMAR" |
| `c1` | 0.045 | `src/model/wind_influence.py` | Alexandridis et al. (2008), citado en `wiki/04_Freire_2019.md` |
| `c2` | 0.131 | `src/model/wind_influence.py` | Alexandridis et al. (2008), citado en `wiki/04_Freire_2019.md` |
| `as_slope` | 0.078 | `src/model/grid.py` | Alexandridis et al. (2008), citado en `wiki/04_Freire_2019.md` |
| `pasos_para_quemarse` | 2 | `evaluador.py`, `grid.py` | Propio |
| `humedad` (PROPAGATOR) | 0.05 | `evaluador.py` | Propio, "POR CONFIRMAR" |
| `escala_p_nominal` (PROPAGATOR) | 1.0 | `evaluador.py` | Usa `P_NOMINAL` de Trucchia et al. (2020) sin escalar |

`prob_ignicion_base` es el parámetro que más influye en el área quemada, y es propio. La literatura que usa el proyecto da p0 = 0.58 (Alexandridis, en `wiki/04_Freire_2019.md`), pero `wiki/Diseno_de_Calibracion.md` lo considera no transferible porque los factores de vegetación son otros. Por eso **el baseline es el modelo sin calibrar con un valor inicial propio, no un modelo con parámetros de la literatura.**

## Para cuestionar 2: ¿usa los mismos parámetros iniciales que la calibración?

**Sí.** La calibración de `main` (`scripts/calibrar_madre_de_dios.py`) toma el baseline de `normalizar_parametros({})` y lo evalúa como primer intento. Ajusta solo `prob_ignicion_base` en el rango [0.01, 0.35] y deja `c1`, `c2`, `as_slope` y `pasos_para_quemarse` en los mismos valores del baseline. La comparación de `docs/calibracion/resultados_base_madre_de_dios.md` usa la misma grilla, la misma máscara y las mismas semillas de validación (1000 a 1029) para el baseline y para el modelo calibrado.

**Conclusión:** la comparación "calibrado contra baseline" es justa, porque solo cambia `prob_ignicion_base`. Al presentarla hay que declarar dos cosas:

1. El baseline parte de `prob_ignicion_base` = 0.30, un valor propio sin fuente, no de un valor de la literatura.
2. Las pérdidas no se calcularon con la misma función:
   - **Notebook de Gael:** 1 − IoU medio, sin penalización de área (`funcion_objetivo` con `peso_penalizacion_area` = 0). Ejecutado con el código actual, que incluye la corrección del viento del commit `ce0e219`, el notebook da 0.992251 en la fórmula base y 0.993136 en PROPAGATOR (celda 10). La versión anterior a esa corrección daba 0.9928 en la fórmula base; la de PROPAGATOR no cambia.
   - **Calibración:** 1 − IoU + 0.05 × error relativo de área.

   No se deben comparar entre sí. Las cifras del baseline comparables con la calibración son las de `resultados_base_madre_de_dios.md`.

