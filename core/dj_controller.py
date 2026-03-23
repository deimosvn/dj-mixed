"""
Controlador DJ simplificado con auto-mix.
Las canciones se reproducen automáticamente y se mezclan con las manos:
  - Distancia entre manos → crossfader (juntas=mezcla, separadas=solo un deck)
  - Altura de cada mano → volumen de su deck
  - Puño cerrado → pausa/play del deck
  - Pinza → activa/desactiva efecto
  - 1 sola mano → controla solo ese deck, el otro sigue en automático
"""

import time
import numpy as np
from utils.filters import OneEuroFilter


class DJController:
    """Controlador DJ intuitivo con mezcla automática."""

    def __init__(self, audio_engine):
        self.audio = audio_engine

        # Estado público para UI
        self.state = {
            "deck_a_gesture": "none",
            "deck_b_gesture": "none",
            "crossfader": 0.5,
            "last_action": "",
            "action_time": 0,
            "hands_distance": 0.0,
            "num_hands": 0,
            "auto_mix": True,
        }

        self._last_toggle_time = {"A": 0, "B": 0}
        self._last_effect_time = {"A": 0, "B": 0}
        self.TOGGLE_COOLDOWN = 0.6
        self.EFFECT_COOLDOWN = 0.5

        # One Euro Filters para crossfader y volumen — suaves y responsivos
        self._cf_filter = OneEuroFilter(min_cutoff=0.8, beta=0.004)
        self._vol_filter = {
            "A": OneEuroFilter(min_cutoff=0.6, beta=0.003),
            "B": OneEuroFilter(min_cutoff=0.6, beta=0.003),
        }

        # Auto-play: ambas canciones arrancan automáticamente
        self._auto_started = False

    def auto_start(self):
        """Inicia ambos decks automáticamente."""
        if not self._auto_started:
            for deck in ["A", "B"]:
                if self.audio.decks[deck].loaded and not self.audio.decks[deck].playing:
                    self.audio.play_deck(deck)
                    # Activar loop para reproducción continua
                    if not self.audio.decks[deck].loop_active:
                        self.audio.toggle_loop(deck)
            self._auto_started = True
            self._set_action("AUTO-MIX ACTIVADO")

    def process_hands(self, gestures: list):
        """Procesa todas las manos detectadas en un frame."""
        self.state["num_hands"] = len(gestures)

        if not self._auto_started:
            self.auto_start()

        if len(gestures) == 0:
            # Sin manos: crossfader regresa suavemente al centro
            cf = self._cf_filter(0.5)
            self.audio.set_crossfader(cf)
            self.state["crossfader"] = cf
            self.state["deck_a_gesture"] = "none"
            self.state["deck_b_gesture"] = "none"
            return

        if len(gestures) == 1:
            self._process_single_hand(gestures[0])
        elif len(gestures) >= 2:
            self._process_two_hands(gestures[0], gestures[1])

    def _process_single_hand(self, gesture):
        """Una sola mano: controla su deck, crossfader se inclina hacia él."""
        deck = "A" if gesture["label"] == "Left" else "B"
        other_deck = "B" if deck == "A" else "A"

        self.state[f"deck_{deck.lower()}_gesture"] = gesture["gesture"]
        self.state[f"deck_{other_deck.lower()}_gesture"] = "auto"

        # Crossfader: una sola mano → se inclina hacia ese deck
        target_cf = 0.3 if deck == "A" else 0.7
        cf = self._cf_filter(target_cf)
        self.audio.set_crossfader(cf)
        self.state["crossfader"] = cf

        # Volumen según altura (filtrado)
        vol = self._vol_filter[deck](gesture["volume"])
        vol = float(np.clip(vol, 0.0, 1.0))
        self.audio.set_volume(deck, vol)

        # Gestos discretos
        self._process_gesture_actions(gesture, deck)

    def _process_two_hands(self, g1, g2):
        """Dos manos: distancia controla crossfader, altura controla volumen."""
        if g1["label"] == "Left":
            left, right = g1, g2
        else:
            left, right = g2, g1

        self.state["deck_a_gesture"] = left["gesture"]
        self.state["deck_b_gesture"] = right["gesture"]

        # ─── DISTANCIA ENTRE MANOS → CROSSFADER ─────────
        dx = right["palm_x"] - left["palm_x"]
        dy = right["palm_y"] - left["palm_y"]
        distance = np.sqrt(dx**2 + dy**2)
        self.state["hands_distance"] = round(distance, 3)

        if distance < 0.15:
            target_cf = 0.5
        else:
            avg_x = (left["palm_x"] + right["palm_x"]) / 2.0
            target_cf = float(np.clip(avg_x, 0.05, 0.95))

        cf = self._cf_filter(target_cf)
        self.audio.set_crossfader(cf)
        self.state["crossfader"] = cf

        # ─── ALTURA DE CADA MANO → VOLUMEN ──────────────
        vol_a = self._vol_filter["A"](left["volume"])
        vol_b = self._vol_filter["B"](right["volume"])
        self.audio.set_volume("A", float(np.clip(vol_a, 0.0, 1.0)))
        self.audio.set_volume("B", float(np.clip(vol_b, 0.0, 1.0)))

        # ─── GESTOS DISCRETOS ────────────────────────────
        self._process_gesture_actions(left, "A")
        self._process_gesture_actions(right, "B")

    def _process_gesture_actions(self, gesture, deck):
        """Procesa gestos discretos: puño=play/pause, pinza=efecto."""
        now = time.time()

        if gesture["gesture"] == "fist" and gesture["triggered"]:
            if now - self._last_toggle_time[deck] > self.TOGGLE_COOLDOWN:
                playing = self.audio.toggle_deck(deck)
                self._last_toggle_time[deck] = now
                self._set_action(f"{'PLAY' if playing else 'PAUSE'} Deck {deck}")

        elif gesture["gesture"] == "pinch" and gesture["triggered"]:
            if now - self._last_effect_time[deck] > self.EFFECT_COOLDOWN:
                fx = self.audio.next_effect(deck)
                self._last_effect_time[deck] = now
                self._set_action(f"FX: {fx.upper()} Deck {deck}")

    def _set_action(self, text):
        self.state["last_action"] = text
        self.state["action_time"] = time.time()

    def get_state(self):
        audio_state = self.audio.get_state()
        return {
            **self.state,
            **audio_state,
            "crossfader": self.audio.crossfader,
        }
