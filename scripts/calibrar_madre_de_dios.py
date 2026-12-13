"""Calibra la fórmula base y valida los resultados en la grilla focal de Madre de Dios."""

import argparse
import json
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import numpy as np
import optuna

from src.calibration.evaluador import (
    calcular_iou,
    error_relativo_area,
    funcion_objetivo,
    normalizar_parametros,
    simular_replica,
)
from src.calibration.madre_de_dios import DATOS, cargar_escenario_mdd
from src.data.ground_truth import cargar_focos_firms, construir_mascara_desde_centroides

PARAMETRO = "prob_ignicion_base"
RANGO = (0.01, 0.35)
BASELINE = normalizar_parametros({}, modo="base")[PARAMETRO]
PESO_AREA = 0.05
SEMILLA_BUSQUEDA = 2026
SEMILLAS_VALIDACION = tuple(range(1000, 1030))
SALIDA = DATOS.parent / "docs/calibracion/resultados_base_madre_de_dios.json"


def optimizar(escenario, sampler, intentos):
    estudio = optuna.create_study(direction="minimize", sampler=sampler)
    estudio.enqueue_trial({PARAMETRO: BASELINE})

    def objetivo(trial):
        probabilidad = trial.suggest_float(PARAMETRO, *RANGO)
        return funcion_objetivo(
            {PARAMETRO: probabilidad}, escenario, peso_penalizacion_area=PESO_AREA
        )

    estudio.optimize(objetivo, n_trials=intentos, n_jobs=1)
    return {
        PARAMETRO: estudio.best_params[PARAMETRO],
        "perdida": estudio.best_value,
        "historial": [
            {PARAMETRO: trial.params[PARAMETRO], "perdida": trial.value}
            for trial in estudio.trials
        ],
    }


def medir(escenario, probabilidad):
    observada = escenario.mascara_observada
    mascaras = np.stack([
        simular_replica({PARAMETRO: probabilidad}, escenario, semilla)
        for semilla in escenario.semillas
    ])
    ious = np.array([calcular_iou(mascara, observada) for mascara in mascaras])
    errores = np.array([error_relativo_area(mascara, observada) for mascara in mascaras])
    areas = mascaras.sum(axis=(1, 2)) * escenario.area_celda_ha
    perdidas = 1 - ious + PESO_AREA * errores
    return {
        PARAMETRO: probabilidad,
        "iou_medio": float(ious.mean()),
        "iou_std": float(ious.std(ddof=1)),
        "iou_consenso": calcular_iou(mascaras.mean(axis=0) >= 0.5, observada),
        "iou_por_semilla": ious.tolist(),
        "area_ha_media": float(areas.mean()),
        "area_ha_std": float(areas.std(ddof=1)),
        "error_area_medio": float(errores.mean()),
        "perdida_media": float(perdidas.mean()),
        "perdida_std": float(perdidas.std(ddof=1)),
    }


def comparar(calibrado, referencia):
    diferencia = np.array(calibrado["iou_por_semilla"]) - referencia["iou_por_semilla"]
    rng = np.random.default_rng(SEMILLA_BUSQUEDA)
    medianas = np.median(rng.choice(diferencia, size=(3000, len(diferencia))), axis=1)
    return {
        "gana_en_primeras_10": int(np.count_nonzero(diferencia[:10] > 0)),
        "gana_total": int(np.count_nonzero(diferencia > 0)),
        "empates": int(np.count_nonzero(diferencia == 0)),
        "total": len(diferencia),
        "mediana_delta_iou": float(np.median(diferencia)),
        "ic95_bootstrap_mediana": np.quantile(medianas, [0.025, 0.975]).tolist(),
    }


def construir_huella(escenario, focos, radio=187.5):
    centroides = np.zeros_like(escenario.mascara_observada, dtype=bool)
    for foco in focos:
        centroides[int(foco["grid_row"]), int(foco["grid_col"])] = True
    return construir_mascara_desde_centroides(
        centroides, escenario.tamano_celda_m,
        radio_huella_m=radio, mascara_agua=escenario.mascara_agua,
    ).mascara


def validar_corte_temporal(escenario, focos, intentos):
    def hora_foco(foco):
        return datetime.fromisoformat(f'{foco["acq_date"]}T{foco["acq_time"].zfill(4)[:2]}:00')

    corte = max(hora_foco(foco) for foco in focos).date()
    entrenamiento = [foco for foco in focos if hora_foco(foco).date() < corte]
    reservados = [foco for foco in focos if hora_foco(foco).date() == corte]
    inicio = min(hora_foco(foco) for foco in entrenamiento)
    fin = max(hora_foco(foco) for foco in entrenamiento)
    pasos = int((fin - inicio).total_seconds() // 3600)
    huella_previa = construir_huella(escenario, entrenamiento)
    huella_reservada = construir_huella(escenario, reservados) & ~huella_previa
    parcial = replace(escenario, pasos_simulacion=pasos, mascara_observada=huella_previa)
    ajuste = optimizar(parcial, optuna.samplers.TPESampler(seed=SEMILLA_BUSQUEDA), intentos)
    final = replace(escenario, semillas=SEMILLAS_VALIDACION)
    retenido = replace(final, mascara_observada=huella_reservada)
    comparaciones = {}
    for etiqueta, probabilidad in (("calibrado", ajuste[PARAMETRO]), ("baseline", BASELINE)):
        comparaciones[etiqueta] = {
            "huella_completa": medir(final, probabilidad),
            "huella_reservada": medir(retenido, probabilidad),
        }
    return {
        "horas_de_ajuste": pasos,
        "celdas_de_ajuste": int(huella_previa.sum()),
        "celdas_reservadas": int(huella_reservada.sum()),
        "focos_reservados": [foco["fire_id"] for foco in reservados],
        "ajuste": ajuste,
        "comparacion": comparaciones,
    }


def validar_sensibilidad(escenario, focos, probabilidad):
    fila, columna = escenario.focos_iniciales[0]
    viento = escenario.serie_viento
    variantes = {
        "direccion_menos_30": replace(escenario, serie_viento=tuple((v, (d - 30) % 360) for v, d in viento)),
        "direccion_mas_30": replace(escenario, serie_viento=tuple((v, (d + 30) % 360) for v, d in viento)),
        "velocidad_por_0_7": replace(escenario, serie_viento=tuple((v * 0.7, d) for v, d in viento)),
        "velocidad_por_1_3": replace(escenario, serie_viento=tuple((v * 1.3, d) for v, d in viento)),
        "foco_una_celda_al_este": replace(escenario, focos_iniciales=((fila, columna + 1),)),
        "huella_5x5": replace(escenario, mascara_observada=construir_huella(
            escenario, focos, radio=2.9 * escenario.tamano_celda_m
        )),
        "m6_0_5": replace(cargar_escenario_mdd(m6=0.5), semillas=escenario.semillas),
    }
    return {
        nombre: comparar(medir(variante, probabilidad), medir(variante, BASELINE))
        for nombre, variante in variantes.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intentos", type=int, default=60, help="evaluaciones por búsqueda")
    parser.add_argument("--salida", type=Path, default=SALIDA, help="ruta del informe JSON")
    args = parser.parse_args()
    if args.intentos < 2:
        parser.error("--intentos debe ser al menos 2")
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    escenario = cargar_escenario_mdd()
    validacion = replace(escenario, semillas=SEMILLAS_VALIDACION)
    focos = cargar_focos_firms(DATOS / "processed/madre_de_dios_firms_100m.csv")

    print("Barrido de 30 valores de probabilidad", flush=True)
    barrido = [
        {PARAMETRO: float(p), "perdida": funcion_objetivo({PARAMETRO: float(p)}, escenario, PESO_AREA)}
        for p in np.linspace(*RANGO, 30)
    ]

    print(f"Optuna y búsqueda aleatoria, {args.intentos} intentos cada uno", flush=True)
    tpe = optimizar(escenario, optuna.samplers.TPESampler(seed=SEMILLA_BUSQUEDA), args.intentos)
    aleatoria = optimizar(escenario, optuna.samplers.RandomSampler(seed=SEMILLA_BUSQUEDA), args.intentos)
    metricas = {
        "baseline": medir(validacion, BASELINE),
        "nulo": medir(validacion, 0.0),
        "tpe": medir(validacion, tpe[PARAMETRO]),
        "aleatoria": medir(validacion, aleatoria[PARAMETRO]),
    }
    print("Validación temporal con los focos del día 18 reservados", flush=True)
    temporal = validar_corte_temporal(escenario, focos, args.intentos)
    print("Sensibilidad al viento, ignición, huella y combustibles", flush=True)
    sensibilidad = validar_sensibilidad(validacion, focos, tpe[PARAMETRO])
    resultado = {
        "formulacion": "base",
        "horas_simuladas": escenario.pasos_simulacion,
        "area_referencia_ha": float(escenario.mascara_observada.sum() * escenario.area_celda_ha),
        "rango": RANGO,
        "peso_error_area": PESO_AREA,
        "semilla_busqueda": SEMILLA_BUSQUEDA,
        "intentos_por_busqueda": args.intentos,
        "semillas_ajuste": escenario.semillas,
        "semillas_validacion": validacion.semillas,
        "optuna_version": optuna.__version__,
        "numpy_version": np.__version__,
        "barrido": barrido,
        "busquedas": {"tpe": tpe, "aleatoria": aleatoria},
        "validacion": metricas,
        "comparacion_pareada": {
            nombre: comparar(metricas["tpe"], metricas[nombre])
            for nombre in ("baseline", "nulo", "aleatoria")
        },
        "corte_temporal": temporal,
        "sensibilidad": sensibilidad,
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", encoding="utf-8", newline="\n") as archivo:
        json.dump(resultado, archivo, ensure_ascii=False, indent=2, allow_nan=False)
        archivo.write("\n")
    print(args.salida)


if __name__ == "__main__":
    main()
