'''Exporta la simulación calibrada de Madre de Dios para Centinela.'''

import argparse
import json
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np

from src.calibration.evaluador import simular_replica
from src.calibration.madre_de_dios import DATOS, cargar_escenario_mdd
from src.data.ground_truth import cargar_focos_firms

RAIZ = DATOS.parent
CALIBRACION = RAIZ / "docs/calibracion/resultados_base_madre_de_dios.json"


def resumir_llegadas(llegadas):
    '''Resume un arreglo (réplica, fila, columna) de primeros pasos de ignición.'''
    probabilidades = (llegadas >= 0).mean(axis=0)
    resumen = []
    for (fila, col), probabilidad in np.ndenumerate(probabilidades):
        registro = {
            "fila": fila,
            "col": col,
            "prob_llegada": float(probabilidad),
            "tiempo_llegada_mediano": None,
            "tiempo_llegada_rango": None,
        }
        if probabilidad:
            pasos = llegadas[:, fila, col]
            pasos = pasos[pasos >= 0]
            registro["tiempo_llegada_mediano"] = float(np.median(pasos))
            registro["tiempo_llegada_rango"] = [int(pasos.min()), int(pasos.max())]
        resumen.append(registro)
    return resumen


def generar_resultados():
    calibracion = json.loads(CALIBRACION.read_text(encoding="utf-8"))
    parametros = {
        "prob_ignicion_base": calibracion["busquedas"]["tpe"]["prob_ignicion_base"],
    }
    escenario = replace(
        cargar_escenario_mdd(),
        semillas=tuple(calibracion["semillas_validacion"]),
    )
    procesados = DATOS / "processed"
    grilla = json.loads((procesados / "madre_de_dios_metadata.json").read_text(encoding="utf-8"))
    focos = cargar_focos_firms(procesados / "madre_de_dios_firms_100m.csv")
    primera_deteccion = min(
        datetime.strptime(foco["acq_date"] + foco["acq_time"].zfill(4), "%Y-%m-%d%H%M")
        for foco in focos
    ).replace(tzinfo=timezone.utc)
    inicio = primera_deteccion.replace(minute=0)

    llegadas = np.stack([
        simular_replica(parametros, escenario, semilla, retornar_llegadas=True)
        for semilla in escenario.semillas
    ])
    replicas = []
    for semilla, grilla_llegadas in zip(escenario.semillas, llegadas):
        plano = grilla_llegadas.ravel()
        indices = np.flatnonzero(plano >= 0)
        replicas.append({
            "semilla": semilla,
            "llegadas": np.column_stack((indices, plano[indices])).tolist(),
        })

    return {
        "version_esquema": 1,
        "simulacion": {
            "zona": grilla["zona"],
            "formulacion": escenario.modo,
            "parametros_calibrados": parametros,
            "filas": escenario.tamano,
            "columnas": escenario.tamano,
            "tamano_celda_m": escenario.tamano_celda_m,
            "crs": grilla["crs"],
            "bbox_utm_m": grilla["bbox_utm_m"],
            "inicio_utc": inicio.isoformat(),
            "primera_deteccion_utc": primera_deteccion.isoformat(),
            "pasos_totales": escenario.pasos_simulacion,
            "horas_por_paso": 1,
            "focos_iniciales": escenario.focos_iniciales,
            "cantidad_replicas": len(replicas),
        },
        "resumen_por_celda": resumir_llegadas(llegadas),
        "replicas": replicas,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, default=RAIZ / "resultados.json")
    salida = parser.parse_args().salida
    resultados = generar_resultados()
    salida.parent.mkdir(parents=True, exist_ok=True)
    temporal = NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=salida.parent, delete=False
    )
    ruta_temporal = Path(temporal.name)
    try:
        with temporal as archivo:
            # Un registro por línea mantiene razonables el tamaño y el diff de la grilla.
            archivo.write(f'{{"version_esquema":{resultados["version_esquema"]},"simulacion":')
            json.dump(resultados["simulacion"], archivo, ensure_ascii=False, allow_nan=False)
            archivo.write(',\n"resumen_por_celda":[\n')
            archivo.write(",\n".join(
                json.dumps(celda, separators=(",", ":"), allow_nan=False)
                for celda in resultados["resumen_por_celda"]
            ))
            archivo.write('\n],\n"replicas":')
            json.dump(resultados["replicas"], archivo, separators=(",", ":"), allow_nan=False)
            archivo.write("}\n")
        ruta_temporal.replace(salida)
    finally:
        ruta_temporal.unlink(missing_ok=True)
    print(salida)


if __name__ == "__main__":
    main()
