# Resultados del modelo para Centinela

El archivo [`resultados.json`](../resultados.json) corresponde al caso histórico de Madre de Dios. Usa la fórmula base con el viento corregido y el parámetro seleccionado por Optuna. Las 30 semillas provienen de la validación del modelo.

Desde la raíz del repositorio, con las dependencias instaladas:

```sh
python -m scripts.exportar_resultados
```

Usa `--salida ruta/resultados.json` para escribir directamente en otra carpeta local.

## Formato v1

- `simulacion` guarda el CRS, la extensión en UTM, el tamaño de celda, el horizonte, el número de réplicas y el instante de inicio del modelo. Cada paso representa una hora. El inicio se fija en la hora entera anterior a la primera detección, que también se incluye.
- `resumen_por_celda` incluye las 10 000 celdas de la grilla. `prob_llegada` es la fracción de réplicas que alcanzan la celda antes de terminar la simulación. `tiempo_llegada_mediano` y `tiempo_llegada_rango` se expresan en horas desde el inicio del modelo y solo usan réplicas que alcanzaron la celda. Para una celda inalcanzada, la probabilidad es 0 y ambos tiempos son `null`. El foco inicial tiene tiempo 0.
- `replicas` incluye las primeras llegadas como pares `[índice, paso]`. El índice es `fila * columnas + col`. Una celda ausente en una réplica corresponde a una celda inalcanzada. Para reconstruir la probabilidad a un paso dado, cuenta cuántas réplicas alcanzaron cada índice hasta ese paso y divide entre el total de réplicas.

Las coordenadas de fila y columna empiezan en cero. El centro de la celda tiene coordenadas UTM `x = xmin + (col + 0.5) * tamano_celda_m` e `y = ymax - (fila + 0.5) * tamano_celda_m`. La grilla focal mide 100 × 100 celdas de 100 m en EPSG:32719. El prototipo de Centinela usa otra grilla para Madre de Dios, de 71 × 53 celdas de 400 m. Usa las coordenadas geográficas para alinear la nueva capa con el mapa.

Para una demo abierta con doble clic, el selector de archivos del navegador puede leer el JSON local con `JSON.parse(await archivo.text())`. Usa `horas_por_paso * 60` para convertir los pasos al reloj de minutos del prototipo.
