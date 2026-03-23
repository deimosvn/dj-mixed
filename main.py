"""
DJ Auto-Mix - Mezcladora DJ con Visión Artificial
==================================================

Las canciones se mezclan automáticamente con tus manos:
    - Mano abierta      → Volumen (sube/baja la mano)
    - Puño cerrado       → Play / Pause
    - Pinza              → Cambiar efecto
    - 2 manos juntas     → Mezcla 50/50
    - 2 manos separadas  → Separar decks
    - Sin manos          → Auto-mix al centro

Teclas:
    Q / ESC              → Salir
    1/2                  → Toggle Deck A/B
    S                    → Seleccionar canciones
    M                    → Mute/Unmute
"""

import sys
import cv2
import numpy as np

from config.settings import (
    CAMERA_INDEX,
    CAMERA_WIDTH,
    CAMERA_HEIGHT,
    CAMERA_FPS,
    WINDOW_NAME,
)
from core.hand_tracker import HandTracker
from core.gesture_recognizer import GestureRecognizer
from core.audio_engine import AudioEngine
from core.dj_controller import DJController
from ui.mixer_display import MixerDisplay
from ui.visual_effects import VisualEffects
from ui.song_selector import select_songs_gui
from utils.helpers import fps_counter


def main():
    print("=" * 60)
    print("  DJ AUTO-MIX")
    print("  Mezcla automatica con vision artificial")
    print("=" * 60)
    print()

    # ─── Cámara ──────────────────────────────────────────────
    print("  [1/5] Abriendo camara...")
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)

    if not cap.isOpened():
        print("  ERROR: No se pudo abrir la camara.")
        sys.exit(1)

    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"  Camara: {actual_w}x{actual_h}")

    # ─── Módulos ─────────────────────────────────────────────
    print("  [2/5] Detector de manos...")
    hand_tracker = HandTracker()

    print("  [3/5] Motor de audio...")
    gesture_recognizer = GestureRecognizer()
    audio_engine = AudioEngine()

    print("  [4/5] Interfaz visual...")
    dj_controller = DJController(audio_engine)
    mixer_display = MixerDisplay(actual_w, actual_h)
    visual_effects = VisualEffects(actual_w, actual_h)

    # ─── Selección de canciones ──────────────────────────────
    print("  [5/5] Selecciona tus canciones...")
    print()
    print("  Coloca musica en la carpeta 'music/'")
    print("  Formatos: .mp3, .wav, .ogg")
    print()

    path_a, path_b = select_songs_gui(cap)

    if path_a:
        audio_engine.load_track("A", path_a)
        print(f"  Deck A: {audio_engine.decks['A'].track_name}")
    if path_b:
        audio_engine.load_track("B", path_b)
        print(f"  Deck B: {audio_engine.decks['B'].track_name}")

    print()
    print("  Listo! Muestra tus manos para mezclar.")
    print()
    print("  CONTROLES:")
    print("    Mano abierta     = Volumen (altura)")
    print("    Puno cerrado     = Play/Pause")
    print("    Pinza            = Cambiar efecto")
    print("    2 manos juntas   = Mezcla 50/50")
    print("    2 manos separadas= Separar decks")
    print("    Q / ESC          = Salir")
    print("    S                = Reseleccionar canciones")
    print("=" * 60)

    # ─── Loop principal ──────────────────────────────────────
    fps_gen = fps_counter()

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            frame = cv2.flip(frame, 1)
            if frame.shape[1] != actual_w or frame.shape[0] != actual_h:
                frame = cv2.resize(frame, (actual_w, actual_h))

            # Detectar manos
            hands_data = hand_tracker.process(frame)

            # Reconocer gestos
            gestures = []
            for hand in hands_data:
                gesture = gesture_recognizer.recognize(hand)
                gestures.append(gesture)

            # Procesar todas las manos juntas (para detectar distancia)
            dj_controller.process_hands(gestures)

            # Estado
            state = dj_controller.get_state()

            # Dibujar
            frame = hand_tracker.draw_landmarks(frame, hands_data)
            frame = visual_effects.update(frame, hands_data, state)
            frame = mixer_display.render(frame, state, hands_data)

            # FPS
            fps = next(fps_gen)
            cv2.putText(
                frame, f"FPS: {fps:.0f}",
                (actual_w - 100, actual_h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.4, (100, 100, 100), 1,
            )

            cv2.imshow(WINDOW_NAME, frame)

            # ─── Teclado ─────────────────────────────────────
            key = cv2.waitKey(1) & 0xFF

            if key == ord("q") or key == 27:
                break
            elif key == ord("1"):
                audio_engine.toggle_deck("A")
                playing = audio_engine.decks["A"].playing
                print(f"  Deck A: {'PLAY' if playing else 'PAUSE'}")
            elif key == ord("2"):
                audio_engine.toggle_deck("B")
                playing = audio_engine.decks["B"].playing
                print(f"  Deck B: {'PLAY' if playing else 'PAUSE'}")
            elif key == ord("s"):
                audio_engine.stop_deck("A")
                audio_engine.stop_deck("B")
                path_a, path_b = select_songs_gui(cap)
                if path_a:
                    audio_engine.load_track("A", path_a)
                if path_b:
                    audio_engine.load_track("B", path_b)
                dj_controller._auto_started = False
            elif key == ord("m"):
                if audio_engine.master_volume > 0:
                    audio_engine.set_master_volume(0)
                    print("  Master: MUTE")
                else:
                    audio_engine.set_master_volume(0.8)
                    print("  Master: ON")

    except KeyboardInterrupt:
        pass

    finally:
        print("\n  Cerrando DJ Auto-Mix...")
        audio_engine.cleanup()
        hand_tracker.release()
        cap.release()
        cv2.destroyAllWindows()
        print("  Hasta la proxima!")


if __name__ == "__main__":
    main()
