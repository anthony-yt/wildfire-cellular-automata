# Calibración de la fórmula base en Madre de Dios

El experimento usa la fórmula del viento corregida, 96 pasos horarios y la grilla focal de 100 × 100 celdas de 100 m.
Se ajustó la probabilidad base de ignición entre 0,01 y 0,35 con pérdida = 1 − IoU + 0,05 × error relativo de área.
Cada método usó 60 intentos, incluidos los parámetros de la línea base como primer intento, y las mismas 10 semillas.
En el ajuste, la pérdida mínima fue 0,971372 para TPE y 0,974823 para la búsqueda aleatoria.
El mejor punto del barrido independiente de 30 valores fue p = 0,127241, con una pérdida de 0,972813.

## Comparación con semillas nuevas

| Modelo | Probabilidad base | IoU medio ± DE | Área media ± DE (ha) | Pérdida media |
|---|---:|---:|---:|---:|
| Línea base | 0,300000 | 0,0080 ± 0,0021 | 6033,3 ± 1212,4 | 6,7465 |
| Sin propagación | 0,000000 | 0,0192 ± 0,0000 | 1,0 ± 0,0 | 1,0298 |
| Optuna (TPE) | 0,123424 | 0,0707 ± 0,0325 | 21,6 ± 23,9 | 0,9636 |
| Búsqueda aleatoria | 0,110629 | 0,0660 ± 0,0355 | 9,9 ± 9,2 | 0,9744 |

| Referencia | TPE gana en las primeras 10 | TPE gana en total | Mediana del ΔIoU | IC 95 % bootstrap de la mediana |
|---|---:|---:|---:|---:|
| Línea base | 9/10 | 29/30 | 0,0683 | 0,0510 a 0,0796 |
| Sin propagación | 8/10 | 24/30 | 0,0568 | 0,0396 a 0,0681 |
| Búsqueda aleatoria | 2/10 | 10/30 | 0,0000 | -0,0023 a 0,0034 |

TPE obtuvo un IoU medio ligeramente mayor que la búsqueda aleatoria, con una ventaja en 10 de 30 pares y una mediana de las diferencias igual a cero. El intervalo bootstrap incluye cero.

![Convergencia de ambas búsquedas y diferencia de IoU por semilla](comparacion_base_madre_de_dios.png)

## Corte temporal y sensibilidad

El corte ajustó el parámetro con las 18 celdas de los focos del 14 y el 17 de agosto y reservó 34 celdas de los focos del día 18. El ajuste temporal eligió p = 0,088515.
En la huella completa, ese ajuste ganó en 9/10 y 29/30 semillas frente a la línea base.
En la huella reservada, el IoU medio fue 0,0000 para el ajuste temporal y 0,0046 para la línea base.
El modelo calibrado con la huella completa superó los umbrales de comparación en 5/5 grupos de sensibilidad. Para viento se exigió cumplir en ambos sentidos de la perturbación.

El ajuste principal mejora frente a la línea base y al modelo sin propagación bajo las semillas nuevas. En el corte temporal, el ajuste no alcanzó la huella reservada del 18 de agosto. Este experimento aporta evidencia de mejora dentro del caso y deja pendiente la capacidad de generalizar a nuevos focos. Las 52 ha son una huella aproximada de detecciones VIIRS y el corte temporal reutiliza el mismo evento.

## Reproducción

Desde la raíz del repositorio, instalar las dependencias y ejecutar:

```sh
python -m pip install -r requirements.txt
python -m scripts.calibrar_madre_de_dios
```

Los intentos, pérdidas, semillas, métricas y versiones quedan en [resultados_base_madre_de_dios.json](resultados_base_madre_de_dios.json).
