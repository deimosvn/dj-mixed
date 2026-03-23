"""
Reconocimiento de gestos simplificado para DJ auto-mix.
Solo 3 gestos: puño (play/pause), mano abierta (control), pinza (efecto).
Incluye suavizado temporal con votación ponderada (frames recientes pesan más).
"""

import time
import numpy as np
from collections import deque
from config.settings import PINCH_THRESHOLD
from utils.filters import OneEuroFilter


class GestureRecognizer:
    """Reconoce gestos simples y calcula posición/altura de cada mano."""

    def __init__(self):
        self._position_history = {}
        self._last_gesture = {}
        self._cooldowns = {}
        # Historial de gestos para suavizado por votación ponderada
        self._gesture_buffer = {}   # label -> deque de últimos N gestos
        self._confirmed_gesture = {}  # label -> gesto confirmado actual
        # Filtros para suavizar volumen
        self._volume_filters = {}  # label -> OneEuroFilter
        self.HISTORY_SIZE = 10
        self.COOLDOWN_SECONDS = 0.4
        self.GESTURE_BUFFER_SIZE = 7  # Votan los últimos 7 frames

    def recognize(self, hand_data: dict) -> dict:
        label = hand_data["label"]
        fingers = hand_data["fingers_up"]
        num_up = hand_data["num_fingers_up"]
        palm = hand_data["palm_center"]
        lms = hand_data["landmarks_norm"]

        if label not in self._position_history:
            self._position_history[label] = deque(maxlen=self.HISTORY_SIZE)
            self._last_gesture[label] = "none"
            self._cooldowns[label] = 0
            self._gesture_buffer[label] = deque(maxlen=self.GESTURE_BUFFER_SIZE)
            self._confirmed_gesture[label] = "open_hand"
            self._volume_filters[label] = OneEuroFilter(min_cutoff=0.8, beta=0.003)

        self._position_history[label].append((palm[0], palm[1], time.time()))

        # Clasificar gesto crudo
        raw_gesture = self._classify_gesture(fingers, num_up, lms)

        # Suavizar por votación ponderada
        self._gesture_buffer[label].append(raw_gesture)
        gesture = self._get_smoothed_gesture(label)

        now = time.time()
        gesture_triggered = False
        if gesture != self._last_gesture.get(label, "none"):
            if now - self._cooldowns.get(label, 0) > self.COOLDOWN_SECONDS:
                gesture_triggered = True
                self._cooldowns[label] = now
                self._last_gesture[label] = gesture

        # Volumen basado en altura (Y invertido), filtrado para suavidad
        raw_volume = float(np.clip(1.0 - palm[1], 0.0, 1.0))
        volume = self._volume_filters[label](raw_volume)
        volume = float(np.clip(volume, 0.0, 1.0))

        return {
            "gesture": gesture,
            "triggered": gesture_triggered,
            "label": label,
            "palm_x": palm[0],
            "palm_y": palm[1],
            "volume": round(volume, 3),
            "fingers_up": fingers,
            "num_fingers": num_up,
        }

    def _classify_gesture(self, fingers, num_up, landmarks_norm):
        """Solo 3 gestos: fist, open_hand, pinch."""
        thumb, index, middle, ring, pinky = fingers

        # Puño: 0 o 1 dedo arriba
        if num_up <= 1:
            return "fist"

        # Pinza: pulgar e índice cercanos
        if thumb and index:
            thumb_tip = np.array(landmarks_norm[4][:2])
            index_tip = np.array(landmarks_norm[8][:2])
            dist = float(np.linalg.norm(thumb_tip - index_tip))
            if dist < PINCH_THRESHOLD:
                return "pinch"

        # Mano abierta: 3+ dedos arriba
        if num_up >= 3:
            return "open_hand"

        return "open_hand"

    def _get_smoothed_gesture(self, label):
        """Votación ponderada: frames recientes cuentan más."""
        buf = self._gesture_buffer[label]
        if len(buf) == 0:
            return self._confirmed_gesture.get(label, "open_hand")

        # Pesos: frames más recientes tienen más peso
        n = len(buf)
        weights = [1.0 + i * 0.5 for i in range(n)]  # [1.0, 1.5, 2.0, ...]

        counts = {}
        total_weight = 0
        for w, g in zip(weights, buf):
            counts[g] = counts.get(g, 0) + w
            total_weight += w

        winner = max(counts, key=counts.get)

        # Requiere mayoría ponderada (55%) para cambiar
        if counts[winner] / total_weight >= 0.55:
            self._confirmed_gesture[label] = winner
            return winner

        # Sin consenso → mantener gesto anterior
        return self._confirmed_gesture.get(label, "open_hand")

    def reset(self, label=None):
        if label:
            self._position_history.pop(label, None)
            self._last_gesture.pop(label, None)
            self._gesture_buffer.pop(label, None)
            self._confirmed_gesture.pop(label, None)
        else:
            self._position_history.clear()
            self._last_gesture.clear()
            self._gesture_buffer.clear()
            self._confirmed_gesture.clear()
