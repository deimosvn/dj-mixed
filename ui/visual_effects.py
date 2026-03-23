"""
Efectos visuales superpuestos al frame de la cámara.
Partículas, pulsos de beat, halos, rastros de manos, etc.
"""

import cv2
import numpy as np
import time


class VisualEffects:
    """Sistema de efectos visuales reactivos para la interfaz DJ."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.particles = []
        self._frame_count = 0
        self._last_beat_time = 0
        self._beat_flash = 0
        self._hand_trails = {"Left": [], "Right": []}
        self.MAX_TRAIL_LENGTH = 30
        self.MAX_PARTICLES = 100

    def update(self, frame, hands_data, state):
        """Actualiza y dibuja todos los efectos visuales.

        Args:
            frame: frame sobre el que dibujar.
            hands_data: datos de las manos detectadas.
            state: estado del controlador DJ.

        Returns:
            Frame con efectos visuales aplicados.
        """
        self._frame_count += 1

        # Actualizar partículas
        self._update_particles()

        # Generar partículas si hay manos en movimiento
        for hand in hands_data:
            self._update_hand_trail(hand)
            self._spawn_hand_particles(hand, state)

        # Beat flash
        if state.get("beat_playing", False):
            bpm = state.get("bpm", 128)
            beat_interval = 60.0 / bpm
            now = time.time()
            if now - self._last_beat_time >= beat_interval:
                self._beat_flash = 1.0
                self._last_beat_time = now

        # Dibujar efectos
        frame = self._draw_hand_trails(frame)
        frame = self._draw_particles(frame)
        frame = self._draw_beat_flash(frame, state)
        frame = self._draw_ambient_glow(frame, state)

        return frame

    def _update_hand_trail(self, hand):
        """Actualiza el rastro visual de una mano."""
        label = hand["label"]
        px = hand["palm_center_px"]
        trail = self._hand_trails.get(label, [])
        trail.append((*px, time.time()))
        if len(trail) > self.MAX_TRAIL_LENGTH:
            trail.pop(0)
        self._hand_trails[label] = trail

    def _spawn_hand_particles(self, hand, state):
        """Genera partículas desde la posición de la mano."""
        if len(self.particles) > self.MAX_PARTICLES:
            return

        px, py = hand["palm_center_px"]
        label = hand["label"]
        num_fingers = hand["num_fingers_up"]

        # Color según deck
        if label == "Left":
            base_color = (255, 80, 0)  # Naranja (Deck A)
        else:
            base_color = (0, 180, 255)  # Cyan (Deck B)

        # Más partículas con más dedos extendidos
        num_particles = max(1, num_fingers // 2)

        for _ in range(num_particles):
            vx = np.random.uniform(-2, 2)
            vy = np.random.uniform(-3, -1)
            lifetime = np.random.uniform(0.3, 1.0)
            size = np.random.randint(2, 6)

            # Variación de color
            r = min(255, max(0, base_color[0] + np.random.randint(-30, 30)))
            g = min(255, max(0, base_color[1] + np.random.randint(-30, 30)))
            b = min(255, max(0, base_color[2] + np.random.randint(-30, 30)))

            self.particles.append({
                "x": float(px),
                "y": float(py),
                "vx": vx,
                "vy": vy,
                "color": (int(r), int(g), int(b)),
                "size": size,
                "life": lifetime,
                "max_life": lifetime,
                "born": time.time(),
            })

    def _update_particles(self):
        """Actualiza posición y vida de cada partícula."""
        now = time.time()
        alive = []
        for p in self.particles:
            age = now - p["born"]
            if age < p["max_life"]:
                p["x"] += p["vx"]
                p["y"] += p["vy"]
                p["vy"] += 0.1  # Gravedad suave
                p["life"] = p["max_life"] - age
                alive.append(p)
        self.particles = alive

    def _draw_particles(self, frame):
        """Dibuja todas las partículas activas."""
        for p in self.particles:
            alpha = p["life"] / p["max_life"]
            size = max(1, int(p["size"] * alpha))
            color = tuple(int(c * alpha) for c in p["color"])
            x, y = int(p["x"]), int(p["y"])
            if 0 <= x < self.w and 0 <= y < self.h:
                cv2.circle(frame, (x, y), size, color, -1)
        return frame

    def _draw_hand_trails(self, frame):
        """Dibuja rastros suaves detrás de cada mano."""
        for label, trail in self._hand_trails.items():
            if len(trail) < 2:
                continue

            color = (255, 80, 0) if label == "Left" else (0, 180, 255)

            for i in range(1, len(trail)):
                alpha = i / len(trail)
                thickness = max(1, int(alpha * 4))
                c = tuple(int(ch * alpha) for ch in color)
                pt1 = (int(trail[i - 1][0]), int(trail[i - 1][1]))
                pt2 = (int(trail[i][0]), int(trail[i][1]))
                cv2.line(frame, pt1, pt2, c, thickness)

        return frame

    def _draw_beat_flash(self, frame, state):
        """Dibuja un flash en sync con el beat."""
        if self._beat_flash > 0.05:
            overlay = frame.copy()
            alpha = self._beat_flash * 0.15
            color = (0, 50, 100)  # Flash cálido
            cv2.rectangle(overlay, (0, 0), (self.w, self.h), color, -1)
            frame = cv2.addWeighted(overlay, alpha, frame, 1.0 - alpha, 0)
            self._beat_flash *= 0.85  # Decay

        return frame

    def _draw_ambient_glow(self, frame, state):
        """Dibuja un resplandor ambiental basado en la actividad."""
        beat_playing = state.get("beat_playing", False)
        if not beat_playing:
            return frame

        # Glow en bordes inferiores
        pulse = abs(np.sin(self._frame_count * 0.05))
        intensity = int(pulse * 40)

        # Gradiente inferior
        for i in range(50):
            alpha = (50 - i) / 50.0 * (intensity / 255.0)
            y = self.h - i
            if y >= 0:
                color = (int(alpha * 200), int(alpha * 50), 0)  # Naranja
                cv2.line(frame, (0, y), (self.w, y), color, 1)

        return frame

    def trigger_beat(self):
        """Dispara manualmente un efecto de beat."""
        self._beat_flash = 1.0

    def clear_trails(self):
        """Limpia todos los rastros."""
        self._hand_trails = {"Left": [], "Right": []}
        self.particles.clear()
