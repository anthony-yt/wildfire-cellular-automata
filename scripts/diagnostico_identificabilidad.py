"""Diagnóstico de identificabilidad de los parámetros de la fórmula base."""

import argparse
import json
from pathlib import Path

import numpy as np
import optuna

from src.calibration.evaluador import (
    calcular_iou,
    error_relativo_area,
    normalizar_parametros,
    simular_replica,
)
from src.calibration.madre_de_dios import DATOS, cargar_escenario_mdd

PESO_AREA = 0.05  # lambda fijado en wiki/Diseno_de_Calibracion.md, sección 3
SEMILLA_BUSQUEDA = 2026  # la misma de scripts/calibrar_madre_de_dios.py
P = "prob_ignicion_base"
# Rangos de diagnóstico: la unión de los de la Task 2.1 y los de wiki/Diseno_de_Calibracion.md.
SECUNDARIOS = {"c1": (0.0, 0.20), "c2": (0.0, 1.0), "as_slope": (0.0, 0.16)}
ESCALAS = {
    "lineal_0.01_0.35": (0.01, 0.35, False),  # la que usa scripts/calibrar_madre_de_dios.py
    "log_0.03_0.30": (0.03, 0.30, True),  # la que propone la Task 2.1
}
BASELINE = normalizar_parametros({}, modo="base")[P]
SALIDA = DATOS.parent / "docs/calibracion/diagnostico_identificabilidad.json"


def medir(parametros, escenario):
    """Métricas por semilla y agregadas, con la pérdida para lambda = 0 y lambda = PESO_AREA."""
    observada = escenario.mascara_observada
    ious, errores, areas = [], [], []
    for semilla in escenario.semillas:
        mascara = simular_replica(parametros, escenario, semilla)
        ious.append(calcular_iou(mascara, observada))
        errores.append(error_relativo_area(mascara, observada))
        areas.append(float(mascara.sum() * escenario.area_celda_ha))
    ious, errores = np.array(ious), np.array(errores)
    perdidas = 1 - ious + PESO_AREA * errores
    return {
        **{clave: float(valor) for clave, valor in parametros.items()},
        "iou_medio": float(ious.mean()),
        "iou_de": float(ious.std(ddof=1)),
        "area_ha_media": float(np.mean(areas)),
        "error_area_medio": float(errores.mean()),
        "perdida_lambda_0": float(1 - ious.mean()),
        "perdida": float(perdidas.mean()),
        "perdida_por_semilla": perdidas.tolist(),
    }


def diferencia_pareada(a, b):
    """Media y error estándar de la diferencia de pérdida (b − a) con las mismas semillas."""
    delta = np.array(b["perdida_por_semilla"]) - np.array(a["perdida_por_semilla"])
    return float(delta.mean()), float(delta.std(ddof=1) / np.sqrt(len(delta)))


def perfil(mapa, nombre):
    """Para cada valor del parámetro secundario, el mejor p de la grilla (perfil de la pérdida)."""
    valores = sorted({fila[nombre] for fila in mapa})
    mejores = [min((f for f in mapa if f[nombre] == v), key=lambda f: f["perdida"]) for v in valores]
    optimo = min(mejores, key=lambda f: f["perdida"])
    peor = max(mejores, key=lambda f: f["perdida"])
    delta, ee = diferencia_pareada(optimo, peor)
    return {
        "puntos": [{nombre: f[nombre], P: f[P], "perdida": f["perdida"], "iou_medio": f["iou_medio"],
                    "area_ha_media": f["area_ha_media"]} for f in mejores],
        "optimo": {nombre: optimo[nombre], P: optimo[P], "perdida": optimo["perdida"]},
        "rango_perdida_perfil": delta,
        "ee_pareado": ee,
        "identificable": bool(delta > 2 * ee),
        "p_optimo_en_borde_de_grilla": any(f[P] == max(g[P] for g in mapa) for f in mejores),
    }


def buscar(escenario, sampler, minimo, maximo, log, intentos, baseline):
    estudio = optuna.create_study(direction="minimize", sampler=sampler)
    estudio.enqueue_trial({P: min(max(baseline, minimo), maximo)})
    estudio.optimize(
        lambda t: medir({P: t.suggest_float(P, minimo, maximo, log=log)}, escenario)["perdida"],
        n_trials=intentos, n_jobs=1,
    )
    valores = [t.params[P] for t in estudio.trials]
    return {
        P: estudio.best_params[P],
        "perdida": estudio.best_value,
        "intentos_entre_0.08_y_0.15": int(sum(0.08 <= v <= 0.15 for v in valores)),
        "intentos": len(valores),
    }


def graficar(resultado, ruta):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ejes = plt.subplots(2, 2, figsize=(11, 8.5))
    barrido = resultado["barrido_p"]
    x = [f[P] for f in barrido]
    eje = ejes[0, 0]
    eje.plot(x, [f["perdida_lambda_0"] for f in barrido], "o-", ms=3, label="λ = 0 (1 − IoU)")
    eje.plot(x, [min(f["perdida"], 2.0) for f in barrido], "s-", ms=3, label="λ = 0.05 (recortada en 2)")
    eje.axvline(BASELINE, color="gray", ls=":", label="baseline (0.30)")
    eje.set_xscale("log")
    eje.set_xticks([0.01, 0.03, 0.1, 0.3], ["0.01", "0.03", "0.1", "0.3"])
    eje.minorticks_off()
    eje.set_xlabel(P)
    eje.set_ylabel("pérdida")
    eje.set_title("a) Pérdida según prob_ignicion_base")
    eje.legend(fontsize=8)
    for eje, nombre in zip((ejes[0, 1], ejes[1, 0], ejes[1, 1]), SECUNDARIOS):
        mapa = resultado["mapas_2d"][nombre]
        ps = sorted({f[P] for f in mapa})
        vs = sorted({f[nombre] for f in mapa})
        z = np.array([[next(f["perdida"] for f in mapa if f[P] == p and f[nombre] == v) for p in ps] for v in vs])
        im = eje.pcolormesh(ps, vs, np.minimum(z, 1.5), shading="nearest", cmap="viridis")
        cresta = resultado["perfiles"][nombre]["puntos"]
        eje.plot([c[P] for c in cresta], [c[nombre] for c in cresta], "w.-", label="mejor p por fila")
        eje.set_xscale("log")
        eje.set_xticks([0.04, 0.06, 0.1, 0.2, 0.4], ["0.04", "0.06", "0.1", "0.2", "0.4"])
        eje.minorticks_off()
        eje.set_xlabel(P)
        eje.set_ylabel(nombre)
        perf = resultado["perfiles"][nombre]
        eje.set_title(f"{'bcd'[list(SECUNDARIOS).index(nombre)]}) {nombre}: Δ perfil = "
                      f"{perf['rango_perdida_perfil']:.4f} (EE {perf['ee_pareado']:.4f})", fontsize=10)
        eje.legend(fontsize=8, loc="upper left")
        fig.colorbar(im, ax=eje, label="pérdida λ = 0.05 (recortada en 1.5)")
    fig.tight_layout()
    fig.savefig(ruta, dpi=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--intentos", type=int, default=60, help="evaluaciones por búsqueda de escala")
    parser.add_argument("--salida", type=Path, default=SALIDA, help="ruta del informe JSON")
    args = parser.parse_args()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    escenario = cargar_escenario_mdd()
    baseline = medir({P: BASELINE}, escenario)

    print("1/4 Barrido de prob_ignicion_base (31 valores, escala log)", flush=True)
    barrido_p = [medir({P: float(p)}, escenario) for p in np.geomspace(0.01, 0.35, 31)]
    p_ref = min(barrido_p, key=lambda f: f["perdida"])[P]

    print(f"2/4 Barridos 1D de c1, c2 y as_slope con p = {p_ref:.4f}", flush=True)
    referencia = medir({P: p_ref}, escenario)
    barridos_1d = {}
    for nombre, (minimo, maximo) in SECUNDARIOS.items():
        filas = [medir({P: p_ref, nombre: float(v)}, escenario) for v in np.linspace(minimo, maximo, 21)]
        peor = max(filas, key=lambda f: f["perdida"])
        delta, ee = diferencia_pareada(referencia, peor)
        barridos_1d[nombre] = {"filas": filas, "mayor_aumento_vs_defecto": delta, "ee_pareado": ee}

    print("3/4 Mapas 2D de p × c1, p × c2 y p × as_slope (18 × 6 cada uno)", flush=True)
    grilla_p = np.geomspace(0.04, 0.40, 18)
    mapas = {
        nombre: [medir({P: float(p), nombre: float(v)}, escenario)
                 for v in np.linspace(minimo, maximo, 6) for p in grilla_p]
        for nombre, (minimo, maximo) in SECUNDARIOS.items()
    }

    print(f"4/4 Escala de búsqueda: TPE y aleatoria, {args.intentos} intentos cada una", flush=True)
    escalas = {}
    for etiqueta, (minimo, maximo, log) in ESCALAS.items():
        escalas[etiqueta] = {
            "tpe": buscar(escenario, optuna.samplers.TPESampler(seed=SEMILLA_BUSQUEDA),
                          minimo, maximo, log, args.intentos, BASELINE),
            "aleatoria": buscar(escenario, optuna.samplers.RandomSampler(seed=SEMILLA_BUSQUEDA),
                                minimo, maximo, log, args.intentos, BASELINE),
        }

    sin_area = min(barrido_p, key=lambda f: f["perdida_lambda_0"])
    resultado = {
        "formulacion": "base",
        "horas_simuladas": escenario.pasos_simulacion,
        "area_referencia_ha": float(escenario.mascara_observada.sum() * escenario.area_celda_ha),
        "semillas": list(escenario.semillas),
        "peso_error_area": PESO_AREA,
        "criterio_identificable": "el perfil (mejor p para cada valor) varía más de 2 errores estándar pareados",
        "optuna_version": optuna.__version__,
        "numpy_version": np.__version__,
        "baseline": baseline,
        "barrido_p": barrido_p,
        "optimo_lambda_0": {P: sin_area[P], "iou_medio": sin_area["iou_medio"],
                            "area_ha_media": sin_area["area_ha_media"]},
        "p_referencia": p_ref,
        "barridos_1d": barridos_1d,
        "mapas_2d": mapas,
        "perfiles": {nombre: perfil(mapa, nombre) for nombre, mapa in mapas.items()},
        "escala_busqueda": escalas,
    }
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", encoding="utf-8", newline="\n") as archivo:
        json.dump(resultado, archivo, ensure_ascii=False, indent=2, allow_nan=False)
        archivo.write("\n")
    graficar(resultado, args.salida.with_suffix(".png"))
    print(args.salida)


if __name__ == "__main__":
    main()
