"""
Configuración global de la mezcladora DJ con visión artificial.
"""

import os

# ─── Rutas ───────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
SAMPLES_DIR = os.path.join(ASSETS_DIR, "samples")
MUSIC_DIR = os.path.join(BASE_DIR, "music")

# Crear carpeta music si no existe
os.makedirs(MUSIC_DIR, exist_ok=True)

# ─── Formatos de audio soportados ───────────────────────────────────────────
AUDIO_EXTENSIONS = (".mp3", ".wav", ".ogg")

# ─── Cámara ──────────────────────────────────────────────────────────────────
CAMERA_INDEX = 0
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720
CAMERA_FPS = 30

# ─── MediaPipe Hands ─────────────────────────────────────────────────────────
MAX_HANDS = 2
DETECTION_CONFIDENCE = 0.35
TRACKING_CONFIDENCE = 0.35

# ─── Audio ───────────────────────────────────────────────────────────────────
AUDIO_SAMPLE_RATE = 44100
AUDIO_BUFFER_SIZE = 2048
AUDIO_CHANNELS = 2  # Estéreo
MAX_VOLUME = 1.0
MIN_VOLUME = 0.0

# ─── Interfaz Visual ────────────────────────────────────────────────────────
WINDOW_NAME = "DJ Vision Mixer"
UI_WIDTH = 1280
UI_HEIGHT = 720

# Colores (BGR para OpenCV)
COLOR_BG = (15, 15, 15)
COLOR_PRIMARY = (255, 100, 0)       # Naranja
COLOR_SECONDARY = (0, 200, 255)     # Cyan
COLOR_ACCENT = (200, 0, 255)        # Magenta
COLOR_SUCCESS = (0, 255, 100)       # Verde
COLOR_WARNING = (0, 200, 255)       # Amarillo
COLOR_DANGER = (0, 0, 255)          # Rojo
COLOR_WHITE = (255, 255, 255)
COLOR_GRAY = (100, 100, 100)
COLOR_DARK_GRAY = (40, 40, 40)
COLOR_DECK_A = (255, 80, 0)         # Naranja (Deck A - mano izquierda)
COLOR_DECK_B = (0, 180, 255)        # Cyan (Deck B - mano derecha)

# ─── Zonas de Control ───────────────────────────────────────────────────────
DECK_A_ZONE = (0.0, 0.0, 0.45, 1.0)
DECK_B_ZONE = (0.55, 0.0, 1.0, 1.0)
CROSSFADER_ZONE = (0.35, 0.80, 0.65, 1.0)

# ─── Gestos ──────────────────────────────────────────────────────────────────
FIST_THRESHOLD = 0.06
PINCH_THRESHOLD = 0.10
SCRATCH_SPEED_THRESHOLD = 0.02
GESTURE_SMOOTHING = 0.3
FINGER_MARGIN = 0.025          # Margen Y para evitar parpadeo de dedos

# ─── Efectos de Audio Profesional ────────────────────────────────────────────
EFFECTS_LIST = ["echo", "flanger", "lowpass", "highpass", "reverb", "bitcrush"]

# ─── EQ ─────────────────────────────────────────────────────────────────────
EQ_BANDS = {
    "low":  {"freq": 200,  "default": 0.5},
    "mid":  {"freq": 2000, "default": 0.5},
    "high": {"freq": 8000, "default": 0.5},
}

# ─── Generación de Sonido ───────────────────────────────────────────────────
SYNTH_ENABLED = True
BPM_DEFAULT = 128
BPM_MIN = 60
BPM_MAX = 200
BEAT_PATTERNS = {
    "kick":   [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0],
    "snare":  [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0],
    "hihat":  [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
    "bass":   [1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 0],
}

# ─── Hot Cues ────────────────────────────────────────────────────────────────
MAX_HOT_CUES = 4

# ─── Loop ────────────────────────────────────────────────────────────────────
LOOP_SIZES_BEATS = [1, 2, 4, 8, 16]
