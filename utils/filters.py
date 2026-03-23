"""
Filtros de suavizado para tracking de manos.
Incluye el One Euro Filter: reduce jitter sin añadir lag perceptible.
"""

import math
import time


class LowPassFilter:
    """Filtro pasa-bajo simple de primer orden."""

    def __init__(self, alpha=0.5):
        self._y = None
        self._alpha = alpha

    def __call__(self, value):
        if self._y is None:
            self._y = value
        else:
            self._y = self._alpha * value + (1.0 - self._alpha) * self._y
        return self._y

    def reset(self):
        self._y = None


class OneEuroFilter:
    """
    One Euro Filter — reduce jitter en señales ruidosas manteniendo baja latencia.

    Parámetros:
        min_cutoff: Frecuencia de corte mínima (Hz). Menor = más suave cuando
                    la señal está quieta. Default 1.0.
        beta:       Coeficiente de velocidad. Mayor = reacciona más rápido a
                    movimientos rápidos. Default 0.007.
        d_cutoff:   Frecuencia de corte para la derivada. Default 1.0.
    """

    def __init__(self, min_cutoff=1.0, beta=0.007, d_cutoff=1.0):
        self._min_cutoff = min_cutoff
        self._beta = beta
        self._d_cutoff = d_cutoff
        self._x_filter = LowPassFilter()
        self._dx_filter = LowPassFilter()
        self._last_time = None

    def _alpha(self, cutoff, dt):
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, value, timestamp=None):
        if timestamp is None:
            timestamp = time.time()

        if self._last_time is None:
            self._last_time = timestamp
            self._x_filter._y = value
            self._dx_filter._y = 0.0
            return value

        dt = timestamp - self._last_time
        if dt <= 0:
            dt = 1e-6
        self._last_time = timestamp

        # Derivada filtrada
        dx = (value - (self._x_filter._y if self._x_filter._y is not None else value)) / dt
        edx = self._dx_filter(dx)

        # Cutoff adaptativo: sube con velocidad
        cutoff = self._min_cutoff + self._beta * abs(edx)

        # Valor filtrado
        alpha = self._alpha(cutoff, dt)
        self._x_filter._alpha = alpha
        return self._x_filter(value)

    def reset(self):
        self._x_filter.reset()
        self._dx_filter.reset()
        self._last_time = None


class PointFilter:
    """Aplica One Euro Filter a un punto 2D (x, y)."""

    def __init__(self, min_cutoff=1.0, beta=0.007):
        self._fx = OneEuroFilter(min_cutoff=min_cutoff, beta=beta)
        self._fy = OneEuroFilter(min_cutoff=min_cutoff, beta=beta)

    def __call__(self, x, y, timestamp=None):
        return self._fx(x, timestamp), self._fy(y, timestamp)

    def reset(self):
        self._fx.reset()
        self._fy.reset()


class MultiPointFilter:
    """Aplica One Euro Filter a N puntos (landmarks) simultáneamente."""

    def __init__(self, num_points=21, min_cutoff=1.5, beta=0.01):
        self._filters = [
            PointFilter(min_cutoff=min_cutoff, beta=beta)
            for _ in range(num_points)
        ]

    def __call__(self, points, timestamp=None):
        """
        points: lista de (x, y) o (x, y, z) tuples.
        Retorna lista con las mismas dimensiones pero suavizadas en x,y.
        """
        result = []
        for i, pt in enumerate(points):
            sx, sy = self._filters[i](pt[0], pt[1], timestamp)
            if len(pt) >= 3:
                result.append((sx, sy, pt[2]))
            else:
                result.append((sx, sy))
        return result

    def reset(self):
        for f in self._filters:
            f.reset()
