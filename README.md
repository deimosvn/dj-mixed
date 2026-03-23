# DJ Auto-Mix - Mezcladora DJ con Vision Artificial

Mezcladora de DJ **automatica** controlada con **tus manos** usando vision artificial.
Carga dos canciones, y el sistema las mezcla automaticamente segun la posicion de tus manos.

---

## Como funciona

1. Seleccionas 2 canciones
2. Las canciones se reproducen automaticamente
3. Controlas la mezcla con tus manos:
   - **Altura de la mano** = volumen del deck
   - **Distancia entre manos** = crossfader (juntas = mezcla, separadas = solo un deck)
   - **Puno cerrado** = pause/play
   - **Pinza** = cambiar efecto

---

## Estructura del Proyecto

```
ia musica/
├── main.py                   # Punto de entrada
├── requirements.txt          # Dependencias
├── music/                    # COLOCA TUS CANCIONES AQUI
│
├── config/
│   └── settings.py           # Configuracion global
│
├── core/
│   ├── hand_tracker.py       # Deteccion de manos (MediaPipe)
│   ├── gesture_recognizer.py # Reconocimiento de gestos (simplificado)
│   ├── audio_engine.py       # Motor de audio
│   └── dj_controller.py      # Controlador DJ auto-mix
│
├── ui/
│   ├── mixer_display.py      # Interfaz visual
│   ├── visual_effects.py     # Efectos visuales
│   └── song_selector.py      # Selector de canciones
│
├── utils/
│   └── helpers.py            # Utilidades
│
└── assets/                   # Modelo de manos
```

---

## Instalacion

### 1. Requisitos
- **Python 3.8+**
- Camara web

### 2. Instalar dependencias

```bash
cd "ia musica"
pip install -r requirements.txt
```

### 3. Agregar musica

Coloca tus archivos de audio en la carpeta `music/`:
- Formatos: `.mp3`, `.wav`, `.ogg`

### 4. Ejecutar

```bash
python main.py
```

---

## Controles con las Manos

| Gesto | Accion |
|-------|--------|
| Mano abierta | Volumen (sube/baja la mano) |
| Puno cerrado | Play / Pause |
| Pinza | Cambiar efecto |
| 2 manos juntas | Mezcla 50/50 |
| 2 manos separadas | Separar decks |
| Sin manos | Auto-mix al centro |

### Asignacion de Decks
- **Mano izquierda** → Deck A (naranja)
- **Mano derecha** → Deck B (cyan)

---

## Teclas

| Tecla | Accion |
|-------|--------|
| `Q` / `ESC` | Salir |
| `S` | Reseleccionar canciones |
| `1` / `2` | Toggle Deck A / B |
| `M` | Mute / Unmute |
| `E` | Ciclar efecto Deck A |
| `L` / `K` | Loop Deck A / Deck B |
| `M` | Mute / Unmute master |
| `R` | Reset efectos y EQ |

---

## Funciones Profesionales

### EQ de 3 Bandas
Controla graves (Low), medios (Mid) y agudos (High) por cada deck con el gesto de tres dedos.

### Cadena de Efectos
6 efectos disponibles: echo, flanger, lowpass, highpass, reverb, bitcrush.
Cicla entre ellos con el gesto de pistola o la tecla E.

### Loop
Activa loops de 1, 2, 4 u 8 beats con el gesto de pulgar arriba.

### Hot Cues
4 puntos de marcacion por deck para saltar instantaneamente.

### Filtro
Mueve la mano abierta horizontalmente para barrer el filtro.

### Pitch / Tempo
Gesto de paz para ajustar la velocidad del deck activo.

---

## Configuracion

Edita `config/settings.py` para ajustar:
- Camara: indice, resolucion, FPS
- Deteccion: confianza, numero de manos
- Audio: sample rate, buffer, BPM
- Visual: colores, tamano de ventana

---

## Solucion de Problemas

| Problema | Solucion |
|----------|----------|
| No detecta la camara | Cambia `CAMERA_INDEX` en settings.py (0, 1, 2) |
| No aparecen canciones | Coloca archivos .mp3/.wav/.ogg en la carpeta `music/` |
| Audio con latencia | Reduce `AUDIO_BUFFER_SIZE` en settings.py |
| FPS bajo | Reduce la resolucion de camara en settings.py |

---

## Tecnologias

- **OpenCV** - Video y UI
- **MediaPipe** - Deteccion de manos
- **Pygame** - Audio
- **NumPy** - Sintesis y calculos
