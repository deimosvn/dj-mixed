"""
Módulo de seguimiento de manos usando MediaPipe Tasks API.
Detecta hasta 2 manos y extrae landmarks en tiempo real.
Compatible con mediapipe >= 0.10.18 (Tasks API).
"""

import os
import time
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python.vision import (
    HandLandmarker,
    HandLandmarkerOptions,
    HandLandmarksConnections,
    RunningMode,
    drawing_utils,
    drawing_styles,
)
from config.settings import MAX_HANDS, DETECTION_CONFIDENCE, TRACKING_CONFIDENCE, FINGER_MARGIN
from utils.filters import MultiPointFilter, PointFilter


# Ruta al modelo descargado
_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "assets",
    "hand_landmarker.task",
)


class HandTracker:
    """Detecta y rastrea manos usando MediaPipe HandLandmarker (Tasks API)."""

    # Índices de landmarks importantes
    WRIST = 0
    THUMB_CMC = 1
    THUMB_MCP = 2
    THUMB_IP = 3
    THUMB_TIP = 4
    INDEX_MCP = 5
    INDEX_PIP = 6
    INDEX_DIP = 7
    INDEX_TIP = 8
    MIDDLE_MCP = 9
    MIDDLE_PIP = 10
    MIDDLE_DIP = 11
    MIDDLE_TIP = 12
    RING_MCP = 13
    RING_PIP = 14
    RING_DIP = 15
    RING_TIP = 16
    PINKY_MCP = 17
    PINKY_PIP = 18
    PINKY_DIP = 19
    PINKY_TIP = 20

    def __init__(self):
        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=_MODEL_PATH),
            running_mode=RunningMode.VIDEO,
            num_hands=MAX_HANDS,
            min_hand_detection_confidence=DETECTION_CONFIDENCE,
            min_hand_presence_confidence=DETECTION_CONFIDENCE,
            min_tracking_confidence=TRACKING_CONFIDENCE,
        )
        self._landmarker = HandLandmarker.create_from_options(options)
        self._frame_shape = None
        self._start_time = time.time()
        self._last_result = None
        self._last_timestamp = 0
        # Historial de estado de dedos por mano para suavizado (hysteresis)
        self._prev_fingers = {}  # label -> [0/1, 0/1, 0/1, 0/1, 0/1]
        # One Euro Filters por mano: suaviza landmarks y elimina jitter
        self._landmark_filters = {}  # label -> MultiPointFilter
        self._palm_filters = {}  # label -> PointFilter
        # Caché de la última detección para interpolar cuando no hay detección
        self._last_hands = {}  # label -> hand_data

    def process(self, frame: np.ndarray):
        """Procesa un frame y detecta manos."""
        self._frame_shape = frame.shape
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        # Usar timestamp real y garantizar monotonicidad
        timestamp_ms = int((time.time() - self._start_time) * 1000)
        if timestamp_ms <= self._last_timestamp:
            timestamp_ms = self._last_timestamp + 1
        self._last_timestamp = timestamp_ms

        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)
        self._last_result = result
        return self._parse_results(result, timestamp_ms)

    def _parse_results(self, result, timestamp_ms):
        """Convierte resultados de HandLandmarker a formato interno."""
        hands_data = []
        h, w, _ = self._frame_shape
        ts = timestamp_ms / 1000.0  # One Euro Filter usa segundos
        detected_labels = set()

        if result.hand_landmarks:
            for idx, (hand_lms, handedness_list) in enumerate(
                zip(result.hand_landmarks, result.handedness)
            ):
                label = handedness_list[0].category_name  # "Left" o "Right"
                score = handedness_list[0].score
                detected_labels.add(label)

                # Crear filtros si no existen para esta mano
                if label not in self._landmark_filters:
                    self._landmark_filters[label] = MultiPointFilter(
                        num_points=21, min_cutoff=1.7, beta=0.01
                    )
                    self._palm_filters[label] = PointFilter(
                        min_cutoff=1.2, beta=0.005
                    )

                # Landmarks sin filtrar
                landmarks_raw = [(lm.x, lm.y, lm.z) for lm in hand_lms]

                # Aplicar One Euro Filter a landmarks — elimina jitter
                landmarks_norm = self._landmark_filters[label](landmarks_raw, ts)

                landmarks_px = [
                    (int(x * w), int(y * h)) for x, y, *_ in landmarks_norm
                ]

                # Centro de la palma (también filtrado)
                palm_indices = [
                    self.WRIST, self.INDEX_MCP, self.MIDDLE_MCP,
                    self.RING_MCP, self.PINKY_MCP,
                ]
                raw_palm_x = float(np.mean([landmarks_norm[i][0] for i in palm_indices]))
                raw_palm_y = float(np.mean([landmarks_norm[i][1] for i in palm_indices]))
                palm_x, palm_y = self._palm_filters[label](raw_palm_x, raw_palm_y, ts)

                # Estado de dedos con suavizado
                fingers_up = self._get_fingers_state(landmarks_norm, label)

                hand_data = {
                    "id": idx,
                    "label": label,
                    "confidence": score,
                    "landmarks_px": landmarks_px,
                    "landmarks_norm": landmarks_norm,
                    "palm_center": (palm_x, palm_y),
                    "palm_center_px": (int(palm_x * w), int(palm_y * h)),
                    "fingers_up": fingers_up,
                    "num_fingers_up": sum(fingers_up),
                    "_hand_landmarks": hand_lms,
                }
                hands_data.append(hand_data)
                self._last_hands[label] = hand_data

        # Limpiar filtros de manos que ya no se detectan
        for label in list(self._last_hands.keys()):
            if label not in detected_labels:
                # Resetear filtros después de ~0.5s sin detección
                self._last_hands.pop(label, None)
                if label in self._landmark_filters:
                    self._landmark_filters[label].reset()
                    self._palm_filters[label].reset()

        return hands_data

    def _get_fingers_state(self, landmarks_norm, label):
        """Determina qué dedos están extendidos con hysteresis para estabilidad.
        Usa comparación dual TIP vs PIP y TIP vs DIP para mayor robustez."""
        prev = self._prev_fingers.get(label, [0, 0, 0, 0, 0])
        fingers = []

        # ─── PULGAR: distancia thumb_tip→index_mcp vs thumb_ip→index_mcp ──
        thumb_tip = np.array(landmarks_norm[self.THUMB_TIP][:2])
        thumb_ip = np.array(landmarks_norm[self.THUMB_IP][:2])
        thumb_mcp = np.array(landmarks_norm[self.THUMB_MCP][:2])
        index_mcp = np.array(landmarks_norm[self.INDEX_MCP][:2])

        dist_tip = np.linalg.norm(thumb_tip - index_mcp)
        dist_ip = np.linalg.norm(thumb_ip - index_mcp)

        margin = FINGER_MARGIN
        if prev[0] == 1:
            fingers.append(1 if dist_tip > dist_ip - margin * 1.5 else 0)
        else:
            fingers.append(1 if dist_tip > dist_ip + margin else 0)

        # ─── DEDOS ÍNDICE A MEÑIQUE: compara TIP vs PIP y TIP vs DIP ─────
        tip_ids = [self.INDEX_TIP, self.MIDDLE_TIP, self.RING_TIP, self.PINKY_TIP]
        pip_ids = [self.INDEX_PIP, self.MIDDLE_PIP, self.RING_PIP, self.PINKY_PIP]
        dip_ids = [self.INDEX_DIP, self.MIDDLE_DIP, self.RING_DIP, self.PINKY_DIP]

        for i, (tip, pip_, dip) in enumerate(zip(tip_ids, pip_ids, dip_ids)):
            tip_y = landmarks_norm[tip][1]
            pip_y = landmarks_norm[pip_][1]
            dip_y = landmarks_norm[dip][1]

            # El dedo está arriba si TIP está encima de PIP Y TIP encima de DIP
            # Esto es más robusto que solo comparar TIP vs PIP
            extended_pip = tip_y < pip_y
            extended_dip = tip_y < dip_y

            if prev[i + 1] == 1:
                # Ya arriba: necesita cerrar ambas comparaciones para bajar
                if not extended_pip and not extended_dip:
                    fingers.append(0)
                elif extended_pip or extended_dip:
                    # Todavía pasa al menos un test → sigue arriba (hysteresis)
                    fingers.append(1)
                else:
                    fingers.append(0)
            else:
                # Abajo: necesita pasar ambas comparaciones con margen para subir
                if tip_y < pip_y - margin and tip_y < dip_y - margin:
                    fingers.append(1)
                else:
                    fingers.append(0)

        self._prev_fingers[label] = fingers
        return fingers

    def draw_landmarks(self, frame: np.ndarray, hands_data: list) -> np.ndarray:
        """Dibuja landmarks de manos sobre el frame."""
        for hand in hands_data:
            raw_lms = hand["_hand_landmarks"]
            drawing_utils.draw_landmarks(
                frame,
                raw_lms,
                HandLandmarksConnections.HAND_CONNECTIONS,
                drawing_styles.get_default_hand_landmarks_style(),
                drawing_styles.get_default_hand_connections_style(),
            )
        return frame

    def get_finger_distances(self, hand_data):
        """Calcula distancias relevantes entre dedos."""
        lms = hand_data["landmarks_norm"]
        return {
            "thumb_index": self._distance(lms[self.THUMB_TIP], lms[self.INDEX_TIP]),
            "thumb_middle": self._distance(lms[self.THUMB_TIP], lms[self.MIDDLE_TIP]),
            "index_middle": self._distance(lms[self.INDEX_TIP], lms[self.MIDDLE_TIP]),
            "palm_size": self._distance(lms[self.WRIST], lms[self.MIDDLE_MCP]),
        }

    @staticmethod
    def _distance(p1, p2):
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2 + (p1[2] - p2[2])**2)

    def release(self):
        self._landmarker.close()
