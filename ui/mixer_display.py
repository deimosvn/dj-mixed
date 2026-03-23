"""
Interfaz visual simplificada de la mezcladora DJ auto-mix.
Muestra decks básicos, crossfader, volumen e indicador de distancia.
"""

import time
import cv2
import numpy as np
from config.settings import (
    UI_WIDTH,
    UI_HEIGHT,
    COLOR_BG,
    COLOR_PRIMARY,
    COLOR_SECONDARY,
    COLOR_ACCENT,
    COLOR_SUCCESS,
    COLOR_WARNING,
    COLOR_DANGER,
    COLOR_WHITE,
    COLOR_GRAY,
    COLOR_DARK_GRAY,
    COLOR_DECK_A,
    COLOR_DECK_B,
)


class MixerDisplay:
    """Renderiza interfaz visual limpia y minimalista."""

    def __init__(self, width=UI_WIDTH, height=UI_HEIGHT):
        self.w = width
        self.h = height
        self._frame_count = 0

    def render(self, frame: np.ndarray, state: dict, hands_data: list) -> np.ndarray:
        self._frame_count += 1

        overlay = frame.copy()
        frame = cv2.addWeighted(overlay, 0.55, np.zeros_like(frame), 0.45, 0)

        frame = self._draw_header(frame, state)
        frame = self._draw_deck_simple(frame, "A", state, x=10, y=65)
        frame = self._draw_deck_simple(frame, "B", state, x=self.w - 280, y=65)
        frame = self._draw_crossfader(frame, state)
        frame = self._draw_distance_indicator(frame, state)
        frame = self._draw_action_bar(frame, state)
        frame = self._draw_hand_indicators(frame, state, hands_data)
        frame = self._draw_controls_help(frame)

        return frame

    def _draw_header(self, frame, state):
        cv2.rectangle(frame, (0, 0), (self.w, 55), (10, 10, 10), -1)
        cv2.rectangle(frame, (0, 55), (self.w, 57), COLOR_PRIMARY, -1)

        cv2.putText(frame, "DJ AUTO-MIX",
                     (self.w // 2 - 120, 38),
                     cv2.FONT_HERSHEY_SIMPLEX, 1.1, COLOR_PRIMARY, 2)

        # LIVE indicator
        deck_a_on = state.get("deck_a", {}).get("playing", False)
        deck_b_on = state.get("deck_b", {}).get("playing", False)
        is_live = deck_a_on or deck_b_on

        if is_live:
            pulse = int(abs(np.sin(self._frame_count * 0.15)) * 255)
            cv2.circle(frame, (30, 30), 10, (0, pulse, 0), -1)
            cv2.putText(frame, "LIVE", (45, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_SUCCESS, 1)
        else:
            cv2.circle(frame, (30, 30), 10, COLOR_GRAY, -1)
            cv2.putText(frame, "IDLE", (45, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_GRAY, 1)

        # Manos detectadas
        num = state.get("num_hands", 0)
        cv2.putText(frame, f"Manos: {num}", (self.w - 140, 38),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_WHITE, 1)

        return frame

    def _draw_deck_simple(self, frame, deck, state, x, y):
        dk = state.get(f"deck_{deck.lower()}", {})
        color = COLOR_DECK_A if deck == "A" else COLOR_DECK_B
        is_playing = dk.get("playing", False)
        panel_w = 270
        panel_h = 220

        # Panel
        cv2.rectangle(frame, (x, y), (x + panel_w, y + panel_h), (15, 15, 15), -1)
        cv2.rectangle(frame, (x, y), (x + panel_w, y + panel_h), color, 2)

        # Header
        cv2.putText(frame, f"DECK {deck}", (x + 10, y + 28),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        status = "PLAYING" if is_playing else "PAUSED"
        sc = COLOR_SUCCESS if is_playing else COLOR_DANGER
        cv2.putText(frame, status, (x + panel_w - 100, y + 28),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.45, sc, 1)

        # Track name
        track_name = dk.get("track_name", "---")
        loaded = dk.get("loaded", False)
        display_name = track_name[:22] + "..." if len(track_name) > 22 else track_name
        cv2.putText(frame, display_name, (x + 10, y + 55),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                     COLOR_WHITE if loaded else COLOR_GRAY, 1)

        # Time
        time_str = dk.get("time_display", "0:00")
        length_str = dk.get("length_display", "0:00")
        cv2.putText(frame, f"{time_str} / {length_str}", (x + 10, y + 75),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, COLOR_GRAY, 1)

        # Progress bar
        progress = dk.get("progress", 0.0)
        bar_x = x + 10
        bar_y = y + 83
        bar_w = panel_w - 20
        bar_h = 8
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), COLOR_DARK_GRAY, -1)
        prog_w = int(bar_w * progress)
        if prog_w > 0:
            cv2.rectangle(frame, (bar_x, bar_y), (bar_x + prog_w, bar_y + bar_h), color, -1)

        # Waveform
        wf_y = y + 97
        wf_h = 30
        cv2.rectangle(frame, (x + 10, wf_y), (x + panel_w - 10, wf_y + wf_h), (12, 12, 12), -1)
        if is_playing:
            w = panel_w - 20
            for i in range(0, w, 2):
                phase = (i + self._frame_count * 3) * 0.05
                amp = np.sin(phase) * 0.4 + np.sin(phase * 2.7) * 0.2
                py = int(wf_y + wf_h // 2 + amp * wf_h * 0.4)
                cv2.line(frame, (x + 10 + i, wf_y + wf_h // 2), (x + 10 + i, py), color, 1)
        cv2.rectangle(frame, (x + 10, wf_y), (x + panel_w - 10, wf_y + wf_h), (50, 50, 50), 1)

        # Volume bar
        vol = dk.get("volume", 0.0)
        vol_y = y + 140
        cv2.putText(frame, "VOL", (x + 10, vol_y), cv2.FONT_HERSHEY_SIMPLEX, 0.35, COLOR_GRAY, 1)
        vbar_x = x + 50
        vbar_w = panel_w - 60
        vbar_h = 14
        cv2.rectangle(frame, (vbar_x, vol_y - 10), (vbar_x + vbar_w, vol_y + 4), COLOR_DARK_GRAY, -1)
        vol_w = int(vbar_w * vol)
        if vol_w > 0:
            vol_color = COLOR_SUCCESS if vol < 0.8 else COLOR_WARNING
            cv2.rectangle(frame, (vbar_x, vol_y - 10), (vbar_x + vol_w, vol_y + 4), vol_color, -1)
        cv2.putText(frame, f"{int(vol*100)}%", (vbar_x + vbar_w + 5, vol_y + 2),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, COLOR_WHITE, 1)

        # Spinning disc
        disc_cx = x + panel_w // 2
        disc_cy = y + 185
        disc_r = 25
        if is_playing:
            angle = (self._frame_count * 3) % 360
            cv2.circle(frame, (disc_cx, disc_cy), disc_r, color, 2)
            cv2.circle(frame, (disc_cx, disc_cy), 5, color, -1)
            rad = np.radians(angle)
            ex = int(disc_cx + disc_r * np.cos(rad))
            ey = int(disc_cy + disc_r * np.sin(rad))
            cv2.line(frame, (disc_cx, disc_cy), (ex, ey), COLOR_WHITE, 2)
        else:
            cv2.circle(frame, (disc_cx, disc_cy), disc_r, COLOR_DARK_GRAY, 2)
            cv2.circle(frame, (disc_cx, disc_cy), 5, COLOR_DARK_GRAY, -1)

        # Current gesture
        gesture_key = f"deck_{deck.lower()}_gesture"
        gesture = state.get(gesture_key, "none")
        cv2.putText(frame, gesture.upper(), (x + 10, y + panel_h - 5),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, color, 1)

        # Effect
        fx = dk.get("current_effect", "---")
        effects = dk.get("effects", [])
        fx_c = COLOR_ACCENT if effects else COLOR_GRAY
        cv2.putText(frame, f"FX: {fx}", (x + panel_w - 120, y + panel_h - 5),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, fx_c, 1)

        return frame

    def _draw_crossfader(self, frame, state):
        cf = state.get("crossfader", 0.5)
        cx = self.w // 2
        y = self.h - 70

        bar_w = 350
        bar_h = 20
        x1 = cx - bar_w // 2
        x2 = cx + bar_w // 2

        cv2.putText(frame, "CROSSFADER", (cx - 50, y - 12),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_GRAY, 1)

        cv2.rectangle(frame, (x1, y), (x2, y + bar_h), COLOR_DARK_GRAY, -1)

        # Gradient fill
        for i in range(bar_w):
            ratio = i / bar_w
            xi = x1 + i
            if ratio < cf:
                intensity = int((1 - ratio) * 80)
                cv2.line(frame, (xi, y + 2), (xi, y + bar_h - 2), (intensity, 30 + intensity, 180), 1)
            else:
                intensity = int(ratio * 80)
                cv2.line(frame, (xi, y + 2), (xi, y + bar_h - 2), (180, 80 + intensity, intensity), 1)

        cv2.rectangle(frame, (x1, y), (x2, y + bar_h), COLOR_GRAY, 1)

        # Knob
        knob_x = int(x1 + cf * bar_w)
        cv2.rectangle(frame, (knob_x - 8, y - 4), (knob_x + 8, y + bar_h + 4), COLOR_WHITE, -1)
        cv2.rectangle(frame, (knob_x - 8, y - 4), (knob_x + 8, y + bar_h + 4), COLOR_PRIMARY, 2)

        cv2.putText(frame, "A", (x1 - 18, y + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_DECK_A, 2)
        cv2.putText(frame, "B", (x2 + 6, y + 16), cv2.FONT_HERSHEY_SIMPLEX, 0.55, COLOR_DECK_B, 2)

        return frame

    def _draw_distance_indicator(self, frame, state):
        """Indicador visual de distancia entre manos."""
        num_hands = state.get("num_hands", 0)
        if num_hands < 2:
            return frame

        dist = state.get("hands_distance", 0.0)
        cx = self.w // 2
        y = self.h - 110

        # Barra de distancia
        bar_w = 200
        x1 = cx - bar_w // 2

        cv2.putText(frame, "DISTANCIA", (cx - 40, y - 5),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.35, COLOR_GRAY, 1)

        cv2.rectangle(frame, (x1, y), (x1 + bar_w, y + 10), COLOR_DARK_GRAY, -1)
        dist_norm = min(dist / 0.8, 1.0)  # Normalizar a 0-1
        fill_w = int(bar_w * dist_norm)
        if fill_w > 0:
            # Verde cuando juntas (mezcla), naranja cuando separadas
            r = int(dist_norm * 255)
            g = int((1 - dist_norm) * 200)
            cv2.rectangle(frame, (x1, y), (x1 + fill_w, y + 10), (0, g, r), -1)

        # Labels
        cv2.putText(frame, "MIX", (x1 - 5, y + 25),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.3, COLOR_SUCCESS, 1)
        cv2.putText(frame, "SPLIT", (x1 + bar_w - 30, y + 25),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.3, COLOR_WARNING, 1)

        return frame

    def _draw_action_bar(self, frame, state):
        action = state.get("last_action", "")
        action_time = state.get("action_time", 0)

        if action and time.time() - action_time < 2.0:
            y = self.h // 2 - 20
            cv2.rectangle(frame, (self.w // 2 - 180, y), (self.w // 2 + 180, y + 40), (10, 10, 10), -1)
            cv2.rectangle(frame, (self.w // 2 - 180, y), (self.w // 2 + 180, y + 40), COLOR_ACCENT, 2)
            text_size = cv2.getTextSize(action, cv2.FONT_HERSHEY_SIMPLEX, 0.65, 2)[0]
            tx = self.w // 2 - text_size[0] // 2
            cv2.putText(frame, action, (tx, y + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, COLOR_WHITE, 2)

        return frame

    def _draw_hand_indicators(self, frame, state, hands_data):
        for hand in hands_data:
            palm_px = hand["palm_center_px"]
            label = hand["label"]
            color = COLOR_DECK_A if label == "Left" else COLOR_DECK_B
            deck = "A" if label == "Left" else "B"

            # Palm circle
            cv2.circle(frame, palm_px, 28, color, 2)
            cv2.putText(frame, f"Deck {deck}", (palm_px[0] - 25, palm_px[1] + 45),
                         cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 2)

        # Linea de distancia entre manos
        if len(hands_data) >= 2:
            p1 = hands_data[0]["palm_center_px"]
            p2 = hands_data[1]["palm_center_px"]
            cv2.line(frame, p1, p2, COLOR_ACCENT, 2)

        # Divider
        mid_x = self.w // 2
        cv2.line(frame, (mid_x, 58), (mid_x, self.h - 130), (40, 40, 40), 1)

        return frame

    def _draw_controls_help(self, frame):
        hx = self.w // 2 - 145
        hy = self.h - 155
        controls = [
            "Mano abierta: Volumen (altura)",
            "Puno cerrado: Play/Pause",
            "Pinza: Cambiar efecto",
            "2 manos juntas: Mezcla 50/50",
            "2 manos separadas: Separar decks",
        ]
        for i, text in enumerate(controls):
            cv2.putText(frame, text, (hx, hy + i * 15),
                         cv2.FONT_HERSHEY_SIMPLEX, 0.3, (70, 70, 70), 1)

        return frame
