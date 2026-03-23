"""
Selector de canciones con interfaz gráfica.
Permite al usuario elegir qué canción cargar en cada Deck.
"""

import os
import cv2
import numpy as np
from config.settings import (
    MUSIC_DIR,
    AUDIO_EXTENSIONS,
    COLOR_PRIMARY,
    COLOR_SECONDARY,
    COLOR_DECK_A,
    COLOR_DECK_B,
    COLOR_WHITE,
    COLOR_GRAY,
    COLOR_DARK_GRAY,
    COLOR_SUCCESS,
    COLOR_ACCENT,
)


def scan_music_folder():
    """Escanea la carpeta music/ y retorna lista de canciones encontradas."""
    songs = []
    search_dirs = [MUSIC_DIR]

    for search_dir in search_dirs:
        if not os.path.exists(search_dir):
            continue
        for root, dirs, files in os.walk(search_dir):
            for f in sorted(files):
                if f.lower().endswith(AUDIO_EXTENSIONS):
                    filepath = os.path.join(root, f)
                    name = os.path.splitext(f)[0]
                    songs.append({
                        "name": name,
                        "filename": f,
                        "path": filepath,
                        "size_mb": round(os.path.getsize(filepath) / (1024 * 1024), 1),
                    })
    return songs


def select_songs_gui(cap=None):
    """Muestra una interfaz gráfica para seleccionar canciones para cada deck.

    Args:
        cap: objeto VideoCapture (no usado, reservado para futuro).

    Returns:
        Tupla (path_deck_a, path_deck_b) o (None, None) si no hay canciones.
    """
    songs = scan_music_folder()

    if not songs:
        print()
        print("  ╔══════════════════════════════════════════════════════════╗")
        print("  ║  No se encontraron canciones en la carpeta 'music/'    ║")
        print("  ║                                                        ║")
        print("  ║  Coloca archivos .mp3, .wav o .ogg en:                 ║")
        print(f"  ║  {MUSIC_DIR:<54} ║")
        print("  ║                                                        ║")
        print("  ║  Se usara el sintetizador integrado.                   ║")
        print("  ╚══════════════════════════════════════════════════════════╝")
        print()
        return None, None

    # Estado del selector
    selected_a = 0
    selected_b = min(1, len(songs) - 1)
    active_deck = "A"  # Qué deck estamos seleccionando
    confirmed = False

    win_name = "DJ Vision Mixer - Seleccionar Canciones"
    width, height = 900, 600

    while not confirmed:
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        frame[:] = (15, 15, 15)

        # Título
        cv2.rectangle(frame, (0, 0), (width, 60), (10, 10, 10), -1)
        cv2.putText(frame, "SELECCIONA TUS CANCIONES",
                     (width // 2 - 220, 40),
                     cv2.FONT_HERSHEY_SIMPLEX, 1.0, COLOR_PRIMARY, 2)

        # Instrucciones
        cv2.putText(frame, "Flechas: navegar | TAB: cambiar deck | ENTER: confirmar | ESC: salir",
                     (50, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.45, COLOR_GRAY, 1)

        # Panel Deck A
        _draw_deck_panel(frame, "A", songs, selected_a, active_deck == "A",
                         x=30, y=100, w=410, h=400)

        # Panel Deck B
        _draw_deck_panel(frame, "B", songs, selected_b, active_deck == "B",
                         x=460, y=100, w=410, h=400)

        # Barra inferior con selección actual
        cv2.rectangle(frame, (0, height - 80), (width, height), (10, 10, 10), -1)
        cv2.putText(frame, f"Deck A: {songs[selected_a]['name'][:30]}",
                     (30, height - 50), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_DECK_A, 1)
        cv2.putText(frame, f"Deck B: {songs[selected_b]['name'][:30]}",
                     (30, height - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, COLOR_DECK_B, 1)

        cv2.putText(frame, "ENTER para comenzar",
                     (width - 250, height - 35),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.6, COLOR_SUCCESS, 2)

        cv2.imshow(win_name, frame)
        key = cv2.waitKey(30) & 0xFF

        if key == 27:  # ESC
            cv2.destroyWindow(win_name)
            return None, None
        elif key == 13:  # ENTER
            confirmed = True
        elif key == 9:  # TAB
            active_deck = "B" if active_deck == "A" else "A"
        elif key == 0:  # Flecha arriba (tecla especial)
            pass
        elif key == 82 or key == 0:  # Arriba
            if active_deck == "A":
                selected_a = (selected_a - 1) % len(songs)
            else:
                selected_b = (selected_b - 1) % len(songs)
        elif key == 84 or key == 1:  # Abajo
            if active_deck == "A":
                selected_a = (selected_a + 1) % len(songs)
            else:
                selected_b = (selected_b + 1) % len(songs)

        # Manejo especial de flechas en Windows (devuelve 2 códigos)
        if key == 224:
            key2 = cv2.waitKey(30) & 0xFF
            if key2 == 72:  # Flecha arriba
                if active_deck == "A":
                    selected_a = (selected_a - 1) % len(songs)
                else:
                    selected_b = (selected_b - 1) % len(songs)
            elif key2 == 80:  # Flecha abajo
                if active_deck == "A":
                    selected_a = (selected_a + 1) % len(songs)
                else:
                    selected_b = (selected_b + 1) % len(songs)

        # Teclas W/S como alternativa para navegar
        if key == ord("w"):
            if active_deck == "A":
                selected_a = (selected_a - 1) % len(songs)
            else:
                selected_b = (selected_b - 1) % len(songs)
        elif key == ord("s"):
            if active_deck == "A":
                selected_a = (selected_a + 1) % len(songs)
            else:
                selected_b = (selected_b + 1) % len(songs)

    cv2.destroyWindow(win_name)

    path_a = songs[selected_a]["path"]
    path_b = songs[selected_b]["path"]

    print(f"  Deck A: {songs[selected_a]['name']}")
    print(f"  Deck B: {songs[selected_b]['name']}")

    return path_a, path_b


def _draw_deck_panel(frame, deck, songs, selected, is_active, x, y, w, h):
    """Dibuja el panel de selección de un deck."""
    color = COLOR_DECK_A if deck == "A" else COLOR_DECK_B
    border_color = color if is_active else COLOR_DARK_GRAY

    # Panel fondo
    cv2.rectangle(frame, (x, y), (x + w, y + h), (20, 20, 20), -1)
    cv2.rectangle(frame, (x, y), (x + w, y + h), border_color, 2 if is_active else 1)

    # Título
    title = f"DECK {deck}"
    if is_active:
        title += " (activo)"
    cv2.putText(frame, title, (x + 10, y + 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)

    # Lista de canciones con scroll
    visible_start = max(0, selected - 6)
    visible_end = min(len(songs), visible_start + 14)

    for i, idx in enumerate(range(visible_start, visible_end)):
        song = songs[idx]
        sy = y + 55 + i * 24
        is_selected = idx == selected

        if is_selected:
            # Fondo resaltado
            cv2.rectangle(frame, (x + 5, sy - 15), (x + w - 5, sy + 7), color, -1)
            text_color = (0, 0, 0)
            prefix = "> "
        else:
            text_color = COLOR_WHITE
            prefix = "  "

        # Nombre + tamaño
        display = f"{prefix}{song['name'][:28]}"
        cv2.putText(frame, display, (x + 10, sy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, text_color, 1)
        cv2.putText(frame, f"{song['size_mb']}MB", (x + w - 60, sy),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.3, text_color if is_selected else COLOR_GRAY, 1)

    # Indicador de scroll
    if len(songs) > 14:
        scroll_h = max(20, int(h * 14 / len(songs)))
        scroll_y = y + 50 + int((h - 60) * visible_start / len(songs))
        cv2.rectangle(frame, (x + w - 8, scroll_y), (x + w - 3, scroll_y + scroll_h),
                      COLOR_GRAY, -1)

    # Total de canciones
    cv2.putText(frame, f"{len(songs)} canciones", (x + 10, y + h - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.35, COLOR_GRAY, 1)
