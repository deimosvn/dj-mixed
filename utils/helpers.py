"""
Funciones de utilidad para la mezcladora DJ.
"""

import numpy as np


def smooth_value(current, target, factor=0.3):
    """Suaviza una transición entre dos valores.

    Args:
        current: valor actual.
        target: valor objetivo.
        factor: factor de suavizado (0=sin cambio, 1=instantáneo).

    Returns:
        Valor suavizado.
    """
    return current + (target - current) * factor


def map_range(value, in_min, in_max, out_min, out_max):
    """Mapea un valor de un rango a otro.

    Args:
        value: valor de entrada.
        in_min, in_max: rango de entrada.
        out_min, out_max: rango de salida.

    Returns:
        Valor mapeado al rango de salida.
    """
    value = max(in_min, min(in_max, value))
    return out_min + (value - in_min) * (out_max - out_min) / (in_max - in_min)


def fps_counter():
    """Generador que calcula FPS en tiempo real.

    Yields:
        FPS actual como float.
    """
    import time
    prev_time = time.time()
    while True:
        curr_time = time.time()
        dt = curr_time - prev_time
        fps = 1.0 / dt if dt > 0 else 0
        prev_time = curr_time
        yield fps
