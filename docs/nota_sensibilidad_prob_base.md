# Nota: sensibilidad de la fórmula base a `prob_base`

## 1. Propósito

Se eligió como baseline oficial el de Gael (`notebooks/simulacion_baseline_madre_de_dios.ipynb`, grilla focal de 100 × 100 celdas de 100 m y máscara observada de 52 ha). Del baseline de Anthony se conserva solo su tabla de sensibilidad a `prob_base`, porque muestra cómo cambia el área quemada al variar ese parámetro.

En el código, el parámetro se llama `prob_ignicion_base` (`src/calibration/evaluador.py`, `NOMBRES_PARAMETROS_BASE`). Se asume que el `prob_base` del Sprint es ese mismo parámetro.

## 2. Tabla de sensibilidad

| `prob_base` | Resultado | Área quemada |
|---:|---|---:|
| 0.05 | El fuego se apaga | No se informa |
| 0.10 | Se propaga | 650 ha |
| 0.30 | Se propaga | 15 667 ha |

## 3. Por qué justifica calibrar `prob_base` en escala logarítmica

1. **La respuesta depende de cuántas veces cambia el parámetro, no de cuánto suma.** Al duplicar `prob_base` (de 0.05 a 0.10), el fuego pasa de apagarse a quemar 650 ha. Al triplicarlo (de 0.10 a 0.30), el área se multiplica por unas 24 veces (15 667 / 650 ≈ 24.1, cálculo sobre las cifras de la tabla). Si la sensibilidad responde a cocientes, la escala natural para explorar el parámetro es la logarítmica.
2. **La zona que decide el resultado está en los valores bajos.** El paso de "se apaga" a "se propaga" ocurre entre 0.05 y 0.10, cerca del extremo inferior del rango propuesto en la Task 2.1 (0.03 a 0.30). Con muestreo uniforme en ese rango, solo cerca del 26 % de los intentos caería por debajo de 0.10, porque (0.10 − 0.03) / (0.30 − 0.03) ≈ 0.26. Con muestreo logarítmico serían cerca del 52 %, porque ln(0.10 / 0.03) / ln(0.30 / 0.03) ≈ 0.52. Con escala logarítmica, el optimizador dedica más intentos a la región donde el modelo cambia de régimen.
3. **La transición brusca también aparece en la grilla oficial.** `wiki/Diseno_de_Calibracion.md` (sección 3, P2) informa que en la grilla de 100 × 100 el área salta de 355 ha a 3 347 ha entre `prob_ignicion_base` = 0.15 y 0.20. `docs/calibracion/parametros_y_rangos.csv` (fila `prob_ignicion_base`) ubica la transición entre 0.10 y 0.20 (de 17 ha a 3 347 ha). Los valores no coinciden con los de la tabla de Anthony, porque se midieron en otras condiciones, pero confirman el mismo patrón cualitativo.

## 4. Limitaciones

- **Grilla distinta a la oficial.** La tabla se midió en "la grilla completa de 50 m". La grilla oficial es la focal de 100 × 100 celdas de 100 m (`data/processed/madre_de_dios_metadata.json`). En el repositorio hay rásteres de Madre de Dios a 50 m de 554 × 653 celdas (`data/raw/vegetation/madre_de_dios_vegetacion_2024_50m.tif`, `data/raw/dem/madre_de_dios_dem_50m.tif`), pero no se pudo confirmar que la tabla se haya medido sobre ellos.
- **Verdad de referencia distinta.** Ese baseline usaba "solo los focos como verdad", no la máscara de 52 ha de `data/processed/madre_de_dios_mascara_observada_100m.npy`.
- **Las áreas absolutas no son comparables con la grilla oficial.** La grilla focal de 100 × 100 celdas de 1 ha cubre 10 000 ha en total, de modo que las 15 667 ha de `prob_base` = 0.30 no caben en ella. La tabla sirve para mostrar la forma de la respuesta (extinción, transición y crecimiento multiplicativo), no para fijar umbrales en la grilla de 100 m.
- **Tres puntos.** Con tres valores de `prob_base` no se puede ubicar con precisión dónde ocurre la transición. Solo se sabe que está entre 0.05 y 0.10 en esas condiciones.
