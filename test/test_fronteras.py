import time

import numpy as np
import pytest

from carrito import estaciones as est
from carrito.fronteras import Rejilla, buscar_fronteras, celda_cercana, distancias, holgura

RES = 0.05


def cuarto(ancho=6.0, alto=4.0, margen=1.0):
    """Cuarto cerrado y conocido, rodeado de desconocido. Origen en su esquina."""
    m = int(margen / RES)
    h, w = int(alto / RES), int(ancho / RES)
    g = np.full((h + 2 * m, w + 2 * m), -1, np.int8)
    g[m:m + h, m:m + w] = 0
    g[m:m + h, [m, m + w - 1]] = 100
    g[[m, m + h - 1], m:m + w] = 100
    return Rejilla(g, RES, -margen, -margen)


def rect(r, x0, y0, x1, y1, valor):
    (f0, c0), (f1, c1) = r.celda(x0, y0), r.celda(x1, y1)
    r.datos[f0:f1, c0:c1] = valor


def test_celda_y_metros_son_inversas():
    r = cuarto()
    assert r.celda(*r.metros(37, 52)) == (37, 52)


def test_cuarto_cerrado_no_tiene_fronteras():
    assert buscar_fronteras(cuarto(), (3, 2)) == []


def test_puerta_abierta_es_frontera():
    r = cuarto()
    rect(r, 5.9, 1.5, 6.05, 2.5, 0)
    f, = buscar_fronteras(r, (1, 2))
    assert f.centro[0] == pytest.approx(6.0, abs=0.15) and f.centro[1] == pytest.approx(2.0, abs=0.15)
    assert f.tamano == pytest.approx(1.0, abs=0.25)
    assert f.distancia == pytest.approx(4.5, abs=0.8)
    # la meta es un sitio donde el carrito cabe
    assert holgura(r)[r.celda(*f.meta)] > 0.24


def test_rendija_se_ignora():
    r = cuarto()
    rect(r, 5.9, 1.9, 6.05, 2.15, 0)
    assert buscar_fronteras(r, (1, 2)) == []


def test_pasillo_mas_angosto_que_el_carrito_se_ignora():
    r = cuarto()
    rect(r, 3.0, 2.0, 5.95, 3.95, -1)           # zona sin ver...
    rect(r, 3.0, 2.0, 5.95, 3.6, 100)           # ...tras un mueble que deja 34 cm
    assert buscar_fronteras(r, (1, 2), tamano_min=0.2) == []
    rect(r, 3.0, 3.0, 5.95, 3.6, -1)            # con 95 cm si cabe
    assert len(buscar_fronteras(r, (1, 2), tamano_min=0.2)) == 1


def test_frontera_inalcanzable_se_ignora():
    r = cuarto()
    rect(r, 5.9, 1.5, 6.05, 2.5, 0)
    rect(r, 3.0, 0.0, 3.1, 4.0, 100)            # pared completa en medio
    assert buscar_fronteras(r, (1, 2)) == []


def test_hueco_entre_rayos_no_es_frontera():
    r = cuarto()
    for x in np.arange(1.0, 5.0, 0.3):
        rect(r, x, 1.0, x + 0.05, 3.0, -1)      # lineas de una celda sin ver
    assert buscar_fronteras(r, (0.6, 2)) == []


def test_prefiere_la_cercana_entre_iguales():
    r = cuarto()
    rect(r, 5.9, 1.5, 6.05, 2.5, 0)
    rect(r, 0.0, 1.5, 0.15, 2.5, 0)
    fs = buscar_fronteras(r, (1.5, 2))
    assert len(fs) == 2 and fs[0].centro[0] < 1


def test_la_meta_no_queda_al_otro_lado_de_la_pared():
    r = cuarto(6, 4)
    rect(r, 3.0, 0.0, 3.1, 3.0, 100)            # dos cuartos unidos por arriba
    rect(r, 3.1, 0.05, 3.5, 2.0, -1)            # sin ver, pegado a la pared por la derecha
    f, = buscar_fronteras(r, (2.3, 1))
    assert f.meta[0] > 3.1
    assert f.distancia > 4


def test_meta_segura_deja_espacio_con_lo_desconocido():
    r = cuarto()
    rect(r, 5.9, 1.5, 6.05, 2.5, 0)
    segura, = buscar_fronteras(r, (1, 2))
    cerca, = buscar_fronteras(r, (1, 2), meta_segura=False)
    assert segura.meta[0] < 5.85 < cerca.meta[0]


def test_descartadas():
    r = cuarto()
    rect(r, 5.9, 1.5, 6.05, 2.5, 0)
    assert buscar_fronteras(r, (1, 2), descartadas=[((6.0, 2.0), (0, 0))]) == []
    meta = buscar_fronteras(r, (1, 2))[0].meta
    assert buscar_fronteras(r, (1, 2), descartadas=[((0, 0), meta)]) == []
    assert len(buscar_fronteras(r, (1, 2), descartadas=[((0, 0), (0, 0))])) == 1


def test_robot_pegado_a_la_pared_o_fuera():
    r = cuarto()
    rect(r, 5.9, 1.5, 6.05, 2.5, 0)
    assert len(buscar_fronteras(r, (0.12, 0.12))) == 1
    assert buscar_fronteras(r, (50, 50)) == []


def test_distancias_rodea_paredes():
    r = cuarto()
    rect(r, 3.0, 0.0, 3.1, 3.0, 100)
    d = distancias(r.libre, [r.celda(1, 1)], RES)
    assert d[r.celda(2.5, 1)] == pytest.approx(1.5, rel=0.1)
    # recto serian 4 m; por encima de la pared son 2 * hypot(2, 2) = 5.7 m
    assert d[r.celda(5, 1)] == pytest.approx(5.7, rel=0.12)


def test_celda_cercana():
    m = np.zeros((20, 20), bool)
    m[10, 14] = True
    assert celda_cercana(m, 10, 10, 5) == (10, 14)
    assert celda_cercana(m, 10, 10, 3) is None


def test_mapa_grande_es_rapido():
    r = cuarto(24, 16)
    rect(r, 23.9, 5, 24.05, 7, 0)
    t = time.perf_counter()
    assert len(buscar_fronteras(r, (1, 2))) == 1
    assert time.perf_counter() - t < 0.5


def test_estaciones_separadas_y_ruta_corta():
    r = cuarto(12, 8)
    rect(r, 6.0, 0.0, 6.1, 6.0, 100)
    ruta, vuelta = est.crear_ruta(r, (1, 1), cuantas=5)
    assert ruta[0]['nombre'] == 'Base' and len(ruta) == 6
    p = np.array([(e['x'], e['y']) for e in ruta])
    d = np.hypot(*(p[:, None] - p[None]).transpose(2, 0, 1)) + 99 * np.eye(len(p))
    assert d.min() > 1.5
    assert all(holgura(r)[r.celda(*q)] > 0.45 for q in p[1:])
    m = est.matriz_recorridos(r, [tuple(q) for q in p])
    azar = min(est.largo(m, [0] + list(np.random.RandomState(i).permutation(range(1, 6)))) for i in range(200))
    assert vuelta <= azar * 1.05


def test_estaciones_lejos_del_borde_del_mapa():
    r = cuarto(6, 4, margen=0)                  # el mapa termina en la pared...
    r.datos[:, -1] = 0                          # ...y a esa pared le falta la columna
    ruta, _ = est.crear_ruta(r, (1, 2), cuantas=4)
    assert len(ruta) > 2
    assert max(e['x'] for e in ruta) < 6.0 - 0.4


def test_camino_recto_y_sin_chocar():
    r = cuarto()
    rect(r, 3.0, 0.0, 3.1, 3.0, 100)
    c = np.array(est.camino(r, (1, 1), (5, 1)))
    # optimo guardando 0.4 m de la esquina: dos tangentes de 2.8 m, un arco y la pared = 6.44 m
    assert np.hypot(*np.diff(c, axis=0).T).sum() < 6.44 * 1.03
    assert len(c) < 15
    for a, b in zip(c, c[1:]):
        for k in np.linspace(0, 1, 30):
            assert holgura(r)[r.celda(*(a + k * (b - a)))] > 0.2


def test_estaciones_guardar_y_leer(tmp_path):
    ruta = [dict(nombre='Base', x=0.0, y=0.0), dict(nombre='Carga', x=1.5, y=-2.0)]
    a = tmp_path / 'e.yaml'
    est.guardar(ruta, a)
    assert est.leer(a) == ruta
    a.write_text('estaciones:\n  - {nombre: A, x: 0, y: 0}\n  - {nombre: a, x: 1, y: 1}\n')
    with pytest.raises(ValueError):
        est.leer(a)
