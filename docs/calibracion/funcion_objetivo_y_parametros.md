# Función objetivo y parámetros de la calibración

## 1. Decisión

**Qué se minimiza:**

$$J(\theta)=1-\frac{1}{K}\sum_{k=1}^{K}\mathrm{IoU}(S_k(\theta),O)+\lambda\,\frac{1}{K}\sum_{k=1}^{K}\frac{|A_k(\theta)-A_O|}{A_O},\qquad K=10,\ \lambda=0.05$$

- $O$ es la máscara observada de 52 ha (`data/processed/madre_de_dios_mascara_observada_100m.npy`).
- $S_k$ y $A_k$ son la máscara quemada y el área de la réplica $k$, con las semillas `SEMILLAS` de `src/calibration/madre_de_dios.py`.
- Se implementa como `funcion_objetivo(theta, escenario, peso_penalizacion_area=0.05)` de `src/calibration/evaluador.py`, sin cambiar código.

**Qué se ajusta y qué se fija:**

| Parámetro | Decisión | Valor o rango | Escala | Origen del valor |
|---|---|---|---|---|
| `prob_ignicion_base` | **Calibrar** | [0.01, 0.35]. El baseline (0.30) se evalúa como primer intento | Lineal | Propio, sin fuente (`docs/decision_baseline_oficial.md`) |
| `c1` | Fijar | 0.045 | — | Alexandridis et al. (2008), vía `wiki/04_Freire_2019.md` |
| `c2` | Fijar | 0.131 | — | Alexandridis et al. (2008) |
| `as_slope` | Fijar | 0.078 | — | Alexandridis et al. (2008) |
| `pasos_para_quemarse` | Fijar | 2 | — | Propio |
| `m6` | Fijar | 1.0 (0.5 solo en las pruebas de ruido) | — | Propio |
| `humedad` | Calibrar solo si se hace la Task 2.4 | [0, 0.30] | Lineal | `Diseno_de_Calibracion.md`, sección 2. No se evaluó en este diagnóstico |

**Diferencias con la propuesta del Sprint 5:**

| Aspecto | Propuesta de la Task 2.1 | Decisión | Motivo |
|---|---|---|---|
| Pérdida | La del notebook de Gael (1 − IoU), más una penalización por área si hace falta | 1 − IoU medio + 0.05 × error relativo de área medio | Sección 2.1 |
| Parámetros calibrados | 4 (`prob_base`, `c1`, `c2`, `as_slope`) | 1 (`prob_ignicion_base`) | Sección 2.2 |
| Rango de `prob_base` | 0.03 a 0.30, escala logarítmica | 0.01 a 0.35, escala lineal | Sección 2.3 |
| `c1`, `c2`, `as_slope` | Rangos 0–0.20, 0–0.50 y 0–0.15 | Fijos en los valores de la literatura | Sección 2.2 |

## 2. Evidencia

Proviene de `scripts/diagnostico_identificabilidad.py`. Usa 96 pasos horarios y las 10 semillas de ajuste. Los resultados completos están en `diagnostico_identificabilidad.json` y la figura en `diagnostico_identificabilidad.png`.

**Control de reproducibilidad:** con el mismo rango y la misma semilla de búsqueda que `scripts/calibrar_madre_de_dios.py`, el diagnóstico obtiene exactamente lo que informa `resultados_base_madre_de_dios.md`:
- TPE: p = 0.123424, pérdida 0.971372.
- Búsqueda aleatoria: p = 0.110629, pérdida 0.974823.

### 2.1 ¿Sin penalización de área, el óptimo es quemarlo todo?

**No.** El Sprint supone que, si la pérdida es solo 1 − IoU, el optimizador subiría `prob_base` hasta quemarlo todo. El barrido de 31 valores (escala log, de 0.01 a 0.35) muestra lo contrario.

| `prob_ignicion_base` | IoU medio | Área media (ha) | Pérdida con λ = 0 | Pérdida con λ = 0.05 |
|---:|---:|---:|---:|---:|
| 0.0100 | 0.0231 | 1.2 | 0.9769 | 1.0258 |
| 0.0750 | 0.0373 | 6.8 | 0.9627 | 1.0061 |
| **0.1205** | **0.0651** | **34.9** | **0.9349** | **0.9731** |
| 0.1527 | 0.0528 | 174.3 | 0.9472 | 1.0957 |
| 0.1935 | 0.0185 | 1 436.3 | 0.9815 | 2.3126 |
| 0.30 (baseline) | 0.0077 | 6 110.5 | 0.9923 | 6.8177 |

- El IoU ya castiga la sobrequema. Con λ = 0 y con λ = 0.05, el óptimo del barrido es el mismo: p = 0.1205.
- Se mantiene λ = 0.05 por dos razones. Fue fijado antes de las corridas (`Diseno_de_Calibracion.md`, sección 3). Y como el error se promedia por réplica, castiga a las réplicas que explotan cerca de la transición de fase.
- **En la práctica, el término de área funciona como la "penalización por área excesiva" que pide el Sprint.** Cuando el modelo quema de menos, el error relativo no pasa de 1, así que suma como mucho 0.05 a la pérdida. Cuando quema de más, no tiene tope: el baseline tiene un error de 116.5, que suma 5.8 a la pérdida.
- Con el viento corregido, la pérdida del baseline con λ = 0 es 0.9923, la misma que da ahora la celda 10 del notebook de Gael (0.992251). Antes de corregir el viento, ese notebook daba 0.9928.

### 2.2 ¿Cuántos parámetros se pueden identificar?

**Método:**
- Mapas de 18 valores de `prob_ignicion_base` (escala log, de 0.04 a 0.40) por 6 valores de cada parámetro secundario.
- Para cada valor del secundario se toma el mejor p. Esa curva es el **perfil** de la pérdida.
- Un parámetro se considera identificable si su perfil varía más de 2 errores estándar pareados (misma semilla, $K$ = 10).
- Además, se hicieron barridos de 21 puntos de cada secundario con p fijo en 0.1205.

| Parámetro | Cambio máximo de la pérdida con p fijo (EE) | Variación del perfil (EE) | Cómo compensa p | ¿Identificable? |
|---|---:|---:|---|---|
| `c1` (0 a 0.20) | 0.224 (0.071) | 0.019 (0.014) | El mejor p baja de 0.135 a 0.090 | No |
| `c2` (0 a 1.0) | 0.082 (0.033) | 0.016 (0.009) | El mejor p sube de 0.090 a 0.233 | No |
| `as_slope` (0 a 0.16) | 0.533 (0.159) | 0.013 (0.008) | El mejor p baja de 0.155 a 0.090 | No |

**Lectura:**
- Con p fijo, los tres parámetros cambian la pérdida más de 2 errores estándar, así que el modelo sí es sensible a ellos.
- Pero `prob_ignicion_base` compensa cada cambio. Sobre la cresta del mapa (la línea blanca de la figura), la pérdida casi no varía.
- Con 52 ha y 6 focos VIIRS, los datos solo informan sobre la intensidad global de la propagación. Esto confirma la postura P1 de `Diseno_de_Calibracion.md` con el código corregido.
- El caso de `as_slope` es estructural. En `src/model/grid.py`, la probabilidad de cada celda es `vegetacion · prob_ignicion_base · exp(as_slope · pendiente)`, con la pendiente de la celda destino. Por eso `as_slope` actúa como un multiplicador espacial de p (`docs/calibracion/parametros_y_rangos.csv`).

**Límites del diagnóstico:**
- `c2` (0.0164 frente a un umbral de 0.0176) y `as_slope` (0.0134 frente a 0.0156) quedan cerca del umbral.
- La grilla de p es gruesa: cada punto multiplica al anterior por 1.145. Eso agrega al perfil un error de discretización del mismo orden que esas diferencias.
- Los mejores puntos de los mapas (`c1` = 0 con 0.9617; `c2` = 0.4 con 0.9637) quedan unos 0.01 por debajo del óptimo con un solo parámetro (0.9714). Esa ganancia está dentro del ruido y sale de elegir el mejor de 108 puntos con las mismas 10 semillas. Para afirmarla haría falta validarla con las semillas nuevas, que es el experimento opcional del paso 6, sección 5, de `Diseno_de_Calibracion.md`.

### 2.3 ¿Escala lineal o logarítmica para `prob_ignicion_base`?

Corrí TPE y búsqueda aleatoria con 60 intentos cada una, la misma semilla (2026) y el baseline como primer intento.

| Escala y rango | TPE: p | TPE: pérdida | Aleatoria: p | Aleatoria: pérdida | Intentos en [0.08, 0.15] (TPE / aleatoria) |
|---|---:|---:|---:|---:|---:|
| Lineal, 0.01 a 0.35 (la de `main`) | 0.123424 | 0.971372 | 0.110629 | 0.974823 | 28 / 13 |
| Logarítmica, 0.03 a 0.30 (la del Sprint) | 0.123349 | 0.971372 | 0.112614 | 0.974320 | 34 / 19 |

- [0.08, 0.15] es aproximadamente la zona del barrido donde la pérdida baja de 1.
- La escala logarítmica pone más intentos en esa zona. Coincide con el argumento de `docs/nota_sensibilidad_prob_base.md`.
- Pero el resultado es el mismo: TPE llega a la misma pérdida (0.971372) con ambas escalas. Con semillas comunes, la pérdida es escalonada en p, y los dos valores caen en el mismo escalón.

**Decisión:** se mantiene la escala lineal en [0.01, 0.35], por tres razones:
1. Fue la que se fijó antes de las corridas.
2. Incluye al baseline (0.30) y valores cercanos al fuego que no se propaga.
3. Da el mismo óptimo que la logarítmica, así que los resultados de `main` no necesitan repetirse.

Conviene pasar a escala logarítmica si se calibran más parámetros o si el presupuesto de evaluaciones baja. Es el caso de PROPAGATOR, que tarda unos 14 s por evaluación (`Diseno_de_Calibracion.md`, sección 4).

## 3. Respuesta a "Para cuestionar"

**¿Cuántos de los 4 parámetros se pueden identificar de verdad?** Uno: la intensidad global, que se representa con `prob_ignicion_base`. Los otros tres cambian la pérdida con p fijo, pero p los compensa (sección 2.2).

**¿Conviene fijar `c1` y `c2` en los valores de la literatura y calibrar solo `prob_base` y `as_slope`?** No. `as_slope` es tan poco identificable como `c1` y `c2`: su perfil es el que menos varía (0.013, con un error estándar de 0.008). Además, en el código actúa como un multiplicador de p. Se fijan los tres en los valores de Alexandridis et al. (2008) y se calibra solo `prob_ignicion_base`.

## 4. Reproducción

Desde la raíz del repositorio:

```sh
python -m pip install -r requirements.txt
python -m scripts.diagnostico_identificabilidad
```

Escribe `docs/calibracion/diagnostico_identificabilidad.json` y `docs/calibracion/diagnostico_identificabilidad.png`.

