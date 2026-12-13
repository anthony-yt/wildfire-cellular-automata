from dataclasses import replace

import numpy as np
import pytest

from scripts.exportar_resultados import resumir_llegadas
from src.calibration.evaluador import escenario_sintetico_base, simular_replica


@pytest.mark.parametrize("modo", ["base", "propagator"])
def test_llegadas_coinciden_con_la_mascara_en_cada_paso(modo):
    escenario = escenario_sintetico_base(tamano=15, pasos=4, modo=modo)
    llegadas = simular_replica({}, escenario, 42, retornar_llegadas=True)

    foco, = escenario.focos_iniciales
    assert llegadas[foco] == 0
    assert np.count_nonzero(llegadas == 0) == 1
    assert np.any(llegadas > 0)
    assert np.all(llegadas[escenario.mascara_agua] == -1)

    for paso in range(1, escenario.pasos_simulacion + 1):
        temprano = replace(escenario, pasos_simulacion=paso)
        quemadas = simular_replica({}, temprano, 42)
        np.testing.assert_array_equal(quemadas, (llegadas >= 0) & (llegadas <= paso))


def test_resumen_omite_inalcanzadas_de_la_mediana():
    llegadas = np.array([[[0, 1, -1]], [[0, 4, -1]], [[0, -1, -1]]])
    resumen = resumir_llegadas(llegadas)
    assert resumen[0]["prob_llegada"] == 1.0
    assert resumen[0]["tiempo_llegada_mediano"] == 0.0
    assert resumen[1]["prob_llegada"] == pytest.approx(2 / 3)
    assert resumen[1]["tiempo_llegada_mediano"] == 2.5
    assert resumen[1]["tiempo_llegada_rango"] == [1, 4]
    assert resumen[2]["prob_llegada"] == 0.0
    assert resumen[2]["tiempo_llegada_mediano"] is None
    assert resumen[2]["tiempo_llegada_rango"] is None
