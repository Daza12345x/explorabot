"""Reparte estaciones por un mapa terminado y las ordena en una ruta corta. Sin ROS."""
import numpy as np
import yaml

from carrito.fronteras import celda_cercana, distancias, holgura


def repartir(rejilla, base, cuantas=6, separacion=2.0, radio=0.24, holgura_min=0.45):
    """[(x, y)] con la base primero. Cada nueva queda lo mas lejos posible de las demas,
    midiendo por donde el carrito puede pasar y no en linea recta."""
    res = rejilla.resolucion
    despeje = holgura(rejilla)
    paso = rejilla.libre & (despeje > radio)
    inicio = celda_cercana(paso, *rejilla.celda(*base), 1.0 / res)
    if inicio is None:
        return [tuple(base)]
    comodas = paso & (despeje > holgura_min)
    # lejos tambien del borde de lo desconocido
    lejania = distancias(paso, [inicio], res)
    puntos = [tuple(base)]
    while len(puntos) <= cuantas:
        valor = np.where(comodas & np.isfinite(lejania), lejania, -1.0)
        # a igual lejania, mejor donde haya mas espacio alrededor
        valor = np.where(valor > 0, valor + 0.8 * np.minimum(despeje, 1.2), -1.0)
        f, c = np.unravel_index(int(np.argmax(valor)), valor.shape)
        if lejania[f, c] < separacion or valor[f, c] < 0:
            break
        puntos.append(rejilla.metros(f, c))
        lejania = np.minimum(lejania, distancias(paso, [(f, c)], res))
    return puntos


def matriz_recorridos(rejilla, puntos, radio=0.24):
    res = rejilla.resolucion
    paso = rejilla.libre & (holgura(rejilla) > radio)
    celdas = [celda_cercana(paso, *rejilla.celda(*p), 1.0 / res) for p in puntos]
    m = np.full((len(puntos),) * 2, np.inf)
    for i, a in enumerate(celdas):
        if a is None:
            continue
        d = distancias(paso, [a], res)
        for j, b in enumerate(celdas):
            if b is not None:
                m[i, j] = d[b]
    return m


def largo(m, orden):
    return float(sum(m[a, b] for a, b in zip(orden, orden[1:] + orden[:1])))


def ordenar(m):
    """Vuelta cerrada desde el punto 0: vecino mas cercano y mejora 2-opt."""
    pendientes, orden = set(range(1, len(m))), [0]
    while pendientes:
        sig = min(pendientes, key=lambda j: m[orden[-1], j])
        orden.append(sig)
        pendientes.remove(sig)
    mejora = True
    while mejora:
        mejora = False
        for i in range(1, len(orden) - 1):
            for j in range(i + 1, len(orden)):
                otro = orden[:i] + orden[i:j + 1][::-1] + orden[j + 1:]
                if largo(m, otro) < largo(m, orden) - 1e-6:
                    orden, mejora = otro, True
    return orden


def camino(rejilla, a, b, radio=0.24):
    """Puntos (x, y) de `a` a `b` por donde cabe el carrito, para dibujar la ruta."""
    res = rejilla.resolucion
    despeje = holgura(rejilla)
    for r in (0.40, 0.32, radio):                  # lo mas lejos de las paredes que se pueda
        paso = rejilla.libre & (despeje > r)
        ca = celda_cercana(paso, *rejilla.celda(*a), 0.6 / res)
        cb = celda_cercana(paso, *rejilla.celda(*b), 0.6 / res)
        if ca is None or cb is None:
            continue
        d = distancias(paso, [cb], res)
        if np.isfinite(d[ca]):
            break
    else:
        return []
    celdas = [ca]                                   # bajar por el campo de distancias
    while celdas[-1] != cb:
        f, c = celdas[-1]
        f0, c0 = max(0, f - 1), max(0, c - 1)
        v = d[f0:f + 2, c0:c + 2]
        i, j = np.unravel_index(int(np.argmin(v)), v.shape)
        if v[i, j] >= d[f, c]:
            break
        celdas.append((int(i + f0), int(j + c0)))

    def se_ven(p, q):
        n = 2 * max(abs(p[0] - q[0]), abs(p[1] - q[1])) + 1
        return paso[np.linspace(p[0], q[0], n).round().astype(int),
                    np.linspace(p[1], q[1], n).round().astype(int)].all()

    recto, i = [celdas[0]], 0                       # estirar el hilo: quita el zigzag
    while i < len(celdas) - 1:
        i = next(j for j in range(len(celdas) - 1, i, -1) if j == i + 1 or se_ven(celdas[i], celdas[j]))
        recto.append(celdas[i])
    return [tuple(a)] + [rejilla.metros(*c) for c in recto] + [tuple(b)]


def crear_ruta(rejilla, base, **opciones):
    """[{nombre, x, y}] en orden de visita, y el largo de la vuelta en metros."""
    puntos = repartir(rejilla, base, **opciones)
    if len(puntos) == 1:
        return [dict(nombre='Base', x=round(float(base[0]), 2), y=round(float(base[1]), 2))], 0.0
    m = matriz_recorridos(rejilla, puntos)
    orden = ordenar(m)
    ruta = [dict(nombre='Base' if k == 0 else f'E{k}',
                 x=round(float(puntos[i][0]), 2), y=round(float(puntos[i][1]), 2))
            for k, i in enumerate(orden)]
    return ruta, largo(m, orden)


def guardar(ruta, archivo):
    with open(archivo, 'w') as f:
        f.write('# Estaciones del carrito, en el orden en que las recorre. Se puede editar:\n'
                '# cambia nombres, mueve puntos (metros, marco map) o agrega y quita lineas.\n'
                'estaciones:\n')
        for e in ruta:
            f.write(f"  - {{nombre: {e['nombre']}, x: {e['x']:.2f}, y: {e['y']:.2f}}}\n")


def leer(archivo):
    with open(archivo) as f:
        datos = (yaml.safe_load(f) or {}).get('estaciones') or []
    ruta = [dict(nombre=str(e['nombre']), x=float(e['x']), y=float(e['y'])) for e in datos]
    nombres = [e['nombre'].lower() for e in ruta]
    if len(set(nombres)) != len(nombres):
        raise ValueError(f'{archivo}: hay estaciones con el mismo nombre')
    return ruta
