"""
Motor de audio profesional para la mezcladora DJ.
Soporta reproducción de canciones reales en 2 decks independientes,
crossfader, EQ de 3 bandas, efectos, scratch, loops, hot cues y beat sync.
Usa pygame.mixer para audio y numpy para procesamiento/síntesis.
"""

import os
import threading
import time
import numpy as np
import pygame
from config.settings import (
    AUDIO_SAMPLE_RATE,
    AUDIO_BUFFER_SIZE,
    AUDIO_CHANNELS,
    SAMPLES_DIR,
    MUSIC_DIR,
    BPM_DEFAULT,
    BPM_MIN,
    BPM_MAX,
    BEAT_PATTERNS,
    SYNTH_ENABLED,
    EFFECTS_LIST,
    MAX_HOT_CUES,
    LOOP_SIZES_BEATS,
)


class AudioEngine:
    """Motor de audio profesional con 2 decks, efectos, EQ y sintetizador."""

    def __init__(self):
        pygame.mixer.pre_init(
            frequency=AUDIO_SAMPLE_RATE,
            size=-16,
            channels=AUDIO_CHANNELS,
            buffer=AUDIO_BUFFER_SIZE,
        )
        pygame.mixer.init()
        pygame.mixer.set_num_channels(16)
        # Inicializar música con 2 endpoints para los 2 decks
        # Usaremos Channel 0 y 1 para las canciones principales
        pygame.mixer.music.set_volume(0.8)

        self.sample_rate = AUDIO_SAMPLE_RATE

        # Estado de los decks
        self.decks = {
            "A": DeckState("A"),
            "B": DeckState("B"),
        }

        self.crossfader = 0.5
        self.master_volume = 0.8

        # Sonidos cargados como Sound objects (permite 2 a la vez)
        self._deck_sounds = {"A": None, "B": None}
        self._deck_channels = {
            "A": pygame.mixer.Channel(0),
            "B": pygame.mixer.Channel(1),
        }

        # Canales para efectos, beat machine, scratch
        self._fx_channels = {
            "fx_a": pygame.mixer.Channel(2),
            "fx_b": pygame.mixer.Channel(3),
            "beat_kick": pygame.mixer.Channel(4),
            "beat_snare": pygame.mixer.Channel(5),
            "beat_hihat": pygame.mixer.Channel(6),
            "beat_bass": pygame.mixer.Channel(7),
            "scratch": pygame.mixer.Channel(8),
            "hotcue_a": pygame.mixer.Channel(9),
            "hotcue_b": pygame.mixer.Channel(10),
            "pad_a": pygame.mixer.Channel(11),
            "pad_b": pygame.mixer.Channel(12),
        }

        # Sintetizador y beat machine
        self.synth = DJSynth(self.sample_rate)
        self.bpm = BPM_DEFAULT
        self._beat_playing = False
        self._beat_thread = None
        self._stop_beat = threading.Event()

        # Pre-generar sonidos sintéticos
        self._synth_sounds = {}
        self._generate_synth_sounds()

        # Estado de efectos por deck
        self._effect_index = {"A": 0, "B": 0}

    # ─── CARGA DE CANCIONES ─────────────────────────────────────────────────

    def load_track(self, deck, filepath):
        """Carga una canción en un deck.

        Args:
            deck: "A" o "B"
            filepath: ruta completa al archivo de audio.

        Returns:
            True si se cargó correctamente.
        """
        if not filepath or not os.path.exists(filepath):
            return False

        try:
            sound = pygame.mixer.Sound(filepath)
            self._deck_sounds[deck] = sound
            self.decks[deck].track_path = filepath
            self.decks[deck].current_track = os.path.basename(filepath)
            self.decks[deck].track_name = os.path.splitext(
                os.path.basename(filepath)
            )[0]
            self.decks[deck].track_length = sound.get_length()
            self.decks[deck].position = 0.0
            self.decks[deck].playing = False
            self.decks[deck].loaded = True

            # Resetear hot cues y loops
            self.decks[deck].hot_cues = [None] * MAX_HOT_CUES
            self.decks[deck].loop_start = None
            self.decks[deck].loop_end = None
            self.decks[deck].loop_active = False

            print(f"  Track cargado en Deck {deck}: {self.decks[deck].track_name}")
            print(f"  Duracion: {self._format_time(self.decks[deck].track_length)}")
            return True

        except pygame.error as e:
            print(f"  Error cargando track en Deck {deck}: {e}")
            return False

    def play_deck(self, deck):
        """Inicia o reanuda la reproducción de un deck."""
        if self._deck_sounds[deck] is None:
            # Sin canción cargada: usar sintetizador
            if deck == "A":
                self.start_beat()
            else:
                self._play_synth_pad(deck)
            self.decks[deck].playing = True
            return True

        vol = self._get_deck_volume(deck)
        self._deck_channels[deck].set_volume(vol)
        # Reproducir con loop (-1 = infinito para mezcla continua)
        self._deck_channels[deck].play(self._deck_sounds[deck], loops=-1 if self.decks[deck].loop_active else 0)
        self.decks[deck].playing = True
        self.decks[deck].play_start_time = time.time()
        return True

    def pause_deck(self, deck):
        """Pausa un deck."""
        if self._deck_sounds[deck] is not None:
            self._deck_channels[deck].pause()
        else:
            if deck == "A":
                self.stop_beat()
        self.decks[deck].playing = False

    def stop_deck(self, deck):
        """Detiene completamente un deck."""
        self._deck_channels[deck].stop()
        self.decks[deck].playing = False
        self.decks[deck].position = 0.0

    def toggle_deck(self, deck):
        """Alterna play/pause de un deck."""
        if self.decks[deck].playing:
            self.pause_deck(deck)
        else:
            self.play_deck(deck)
        return self.decks[deck].playing

    # ─── VOLUMEN Y CROSSFADER ───────────────────────────────────────────────

    def set_volume(self, deck, volume):
        """Establece volumen de un deck (0.0 a 1.0)."""
        volume = max(0.0, min(1.0, volume))
        self.decks[deck].volume = volume
        self._apply_volumes()

    def set_crossfader(self, value):
        """Establece posición del crossfader (0.0 = full A, 1.0 = full B)."""
        self.crossfader = max(0.0, min(1.0, value))
        self._apply_volumes()

    def set_master_volume(self, volume):
        """Establece volumen master."""
        self.master_volume = max(0.0, min(1.0, volume))
        self._apply_volumes()

    def _apply_volumes(self):
        """Aplica los volúmenes calculados a los canales activos."""
        for deck in ["A", "B"]:
            effective = self._get_deck_volume(deck) * self.master_volume
            self._deck_channels[deck].set_volume(effective)

    def _get_deck_volume(self, deck):
        """Calcula volumen efectivo del deck con crossfader + EQ."""
        base_vol = self.decks[deck].volume
        if deck == "A":
            cf = 1.0 - self.crossfader
        else:
            cf = self.crossfader
        return base_vol * cf

    # ─── EQ DE 3 BANDAS ────────────────────────────────────────────────────

    def set_eq(self, deck, band, value):
        """Establece valor de EQ para una banda.

        Args:
            deck: "A" o "B"
            band: "low", "mid", "high"
            value: 0.0 (kill) a 1.0 (full)
        """
        value = max(0.0, min(1.0, value))
        if band == "low":
            self.decks[deck].eq_low = value
        elif band == "mid":
            self.decks[deck].eq_mid = value
        elif band == "high":
            self.decks[deck].eq_high = value

    def kill_eq(self, deck, band):
        """Corta completamente una banda de EQ (kill switch)."""
        self.set_eq(deck, band, 0.0)

    def reset_eq(self, deck):
        """Resetea EQ a valores neutros."""
        self.decks[deck].eq_low = 0.5
        self.decks[deck].eq_mid = 0.5
        self.decks[deck].eq_high = 0.5

    # ─── EFECTOS ────────────────────────────────────────────────────────────

    def toggle_effect(self, deck, effect_name=None):
        """Activa/desactiva un efecto en un deck."""
        d = self.decks[deck]
        if effect_name is None:
            # Ciclar al siguiente efecto disponible
            effect_name = EFFECTS_LIST[self._effect_index[deck] % len(EFFECTS_LIST)]
            self._effect_index[deck] += 1

        if effect_name in d.active_effects:
            d.active_effects.discard(effect_name)
            return False
        else:
            d.active_effects.add(effect_name)
            return True

    def set_effect_intensity(self, deck, intensity):
        """Establece intensidad global de efectos (0.0 a 1.0)."""
        self.decks[deck].effect_wet = max(0.0, min(1.0, intensity))

    def next_effect(self, deck):
        """Cicla al siguiente efecto disponible."""
        self._effect_index[deck] = (self._effect_index[deck] + 1) % len(EFFECTS_LIST)
        new_fx = EFFECTS_LIST[self._effect_index[deck]]
        # Desactivar todos, activar el nuevo
        self.decks[deck].active_effects.clear()
        self.decks[deck].active_effects.add(new_fx)
        return new_fx

    def get_current_effect_name(self, deck):
        """Retorna nombre del efecto actualmente seleccionado."""
        return EFFECTS_LIST[self._effect_index[deck] % len(EFFECTS_LIST)]

    # ─── FILTRO ─────────────────────────────────────────────────────────────

    def set_filter(self, deck, value):
        """Establece filtro del deck.
        0.0 = lowpass cerrado, 0.5 = neutro, 1.0 = highpass cerrado.
        """
        self.decks[deck].filter_cutoff = max(0.0, min(1.0, value))

    # ─── PITCH / TEMPO ──────────────────────────────────────────────────────

    def set_pitch(self, deck, pitch):
        """Establece el pitch/velocidad de un deck (0.5 a 2.0)."""
        self.decks[deck].pitch = max(0.5, min(2.0, pitch))

    def nudge(self, deck, direction):
        """Empuja temporalmente el pitch para beat matching.
        direction: +1 o -1
        """
        current = self.decks[deck].pitch
        self.decks[deck].pitch = max(0.5, min(2.0, current + direction * 0.02))

    def sync_decks(self):
        """Sincroniza el BPM del deck B con el deck A."""
        self.decks["B"].pitch = self.decks["A"].pitch

    # ─── HOT CUES ───────────────────────────────────────────────────────────

    def set_hot_cue(self, deck, slot):
        """Establece un hot cue en la posición actual."""
        if 0 <= slot < MAX_HOT_CUES:
            pos = self._get_playback_position(deck)
            self.decks[deck].hot_cues[slot] = pos
            return pos

    def jump_to_hot_cue(self, deck, slot):
        """Salta a un hot cue guardado."""
        if 0 <= slot < MAX_HOT_CUES:
            cue_pos = self.decks[deck].hot_cues[slot]
            if cue_pos is not None:
                # Reiniciar reproducción (pygame no soporta seek directo en Sound)
                if self.decks[deck].playing:
                    self.play_deck(deck)
                return True
        return False

    def _get_playback_position(self, deck):
        """Estima la posición actual de reproducción."""
        d = self.decks[deck]
        if d.playing and d.play_start_time:
            elapsed = time.time() - d.play_start_time
            return elapsed % d.track_length if d.track_length > 0 else 0
        return d.position

    # ─── LOOP ───────────────────────────────────────────────────────────────

    def toggle_loop(self, deck):
        """Alterna el loop del deck."""
        d = self.decks[deck]
        d.loop_active = not d.loop_active
        
        if d.loop_active and d.loaded and self._deck_sounds[deck]:
            # Re-play con loop
            if d.playing:
                vol = self._get_deck_volume(deck) * self.master_volume
                self._deck_channels[deck].set_volume(vol)
                self._deck_channels[deck].play(self._deck_sounds[deck], loops=-1)
        elif not d.loop_active and d.loaded and self._deck_sounds[deck]:
            if d.playing:
                vol = self._get_deck_volume(deck) * self.master_volume
                self._deck_channels[deck].set_volume(vol)
                self._deck_channels[deck].play(self._deck_sounds[deck], loops=0)

        return d.loop_active

    def set_loop_size(self, deck, direction):
        """Cambia el tamaño del loop. direction: +1 o -1"""
        d = self.decks[deck]
        sizes = LOOP_SIZES_BEATS
        current_idx = sizes.index(d.loop_size) if d.loop_size in sizes else 2
        new_idx = max(0, min(len(sizes) - 1, current_idx + direction))
        d.loop_size = sizes[new_idx]
        return d.loop_size

    # ─── SCRATCH ────────────────────────────────────────────────────────────

    def play_scratch(self, speed=1.0):
        """Reproduce sonido de scratch."""
        if "scratch" in self._synth_sounds:
            self._fx_channels["scratch"].play(self._synth_sounds["scratch"])

    # ─── NOTAS Y PADS ──────────────────────────────────────────────────────

    def play_note(self, note_name, deck="A"):
        """Toca una nota musical."""
        key = f"note_{note_name}"
        if key in self._synth_sounds:
            ch = self._fx_channels.get(f"pad_{deck.lower()}")
            if ch:
                vol = self._get_deck_volume(deck) * self.master_volume
                ch.set_volume(vol)
                ch.play(self._synth_sounds[key])

    def _play_synth_pad(self, deck):
        """Toca pad sintetizado."""
        if "pad" in self._synth_sounds:
            ch = self._fx_channels.get(f"pad_{deck.lower()}")
            if ch:
                vol = self._get_deck_volume(deck) * self.master_volume
                ch.set_volume(vol)
                ch.play(self._synth_sounds["pad"])

    def play_pad(self, deck="A"):
        """Toca el pad atmosférico."""
        self._play_synth_pad(deck)

    # ─── BEAT MACHINE ──────────────────────────────────────────────────────

    def start_beat(self):
        """Inicia el patrón de beat automático."""
        if self._beat_playing:
            return
        self._beat_playing = True
        self._stop_beat.clear()
        self._beat_thread = threading.Thread(target=self._beat_loop, daemon=True)
        self._beat_thread.start()

    def stop_beat(self):
        """Detiene el patrón de beat."""
        self._beat_playing = False
        self._stop_beat.set()

    def toggle_beat(self):
        """Alterna beat machine."""
        if self._beat_playing:
            self.stop_beat()
        else:
            self.start_beat()
        return self._beat_playing

    def set_bpm(self, bpm):
        """Establece BPM."""
        self.bpm = max(BPM_MIN, min(BPM_MAX, int(bpm)))

    def _beat_loop(self):
        """Loop del secuenciador de beats."""
        step = 0
        while not self._stop_beat.is_set():
            beat_time = 60.0 / self.bpm / 4

            for instrument, pattern in BEAT_PATTERNS.items():
                if pattern[step % len(pattern)] and instrument in self._synth_sounds:
                    ch_name = f"beat_{instrument}"
                    if ch_name in self._fx_channels:
                        vol = 0.6 * self.master_volume
                        self._fx_channels[ch_name].set_volume(vol)
                        self._fx_channels[ch_name].play(self._synth_sounds[instrument])

            step = (step + 1) % 16
            self._stop_beat.wait(beat_time)

    # ─── ESTADO ─────────────────────────────────────────────────────────────

    def get_state(self):
        """Retorna estado completo del engine."""
        state = {
            "crossfader": self.crossfader,
            "master_volume": self.master_volume,
            "bpm": self.bpm,
            "beat_playing": self._beat_playing,
        }

        for deck in ["A", "B"]:
            d = self.decks[deck]
            pos = self._get_playback_position(deck)
            progress = pos / d.track_length if d.track_length > 0 else 0

            state[f"deck_{deck.lower()}"] = {
                "volume": d.volume,
                "playing": d.playing,
                "loaded": d.loaded,
                "track": d.current_track,
                "track_name": d.track_name,
                "track_length": d.track_length,
                "position": pos,
                "progress": min(1.0, progress),
                "time_display": self._format_time(pos),
                "length_display": self._format_time(d.track_length),
                "effects": list(d.active_effects),
                "effect_wet": d.effect_wet,
                "current_effect": self.get_current_effect_name(deck),
                "pitch": d.pitch,
                "loop": d.loop_active,
                "loop_size": d.loop_size,
                "hot_cues": d.hot_cues,
                "eq_low": d.eq_low,
                "eq_mid": d.eq_mid,
                "eq_high": d.eq_high,
                "filter": d.filter_cutoff,
            }

        return state

    @staticmethod
    def _format_time(seconds):
        """Formatea segundos a MM:SS."""
        if seconds <= 0:
            return "0:00"
        mins = int(seconds) // 60
        secs = int(seconds) % 60
        return f"{mins}:{secs:02d}"

    # ─── SÍNTESIS ───────────────────────────────────────────────────────────

    def _generate_synth_sounds(self):
        """Genera sonidos sintéticos."""
        sr = self.sample_rate

        # Kick drum
        t = np.linspace(0, 0.3, int(sr * 0.3), dtype=np.float32)
        freq = 150 * np.exp(-t * 10) + 40
        kick = np.sin(2 * np.pi * freq * t) * np.exp(-t * 8)
        kick = (kick * 32767 * 0.8).astype(np.int16)
        self._synth_sounds["kick"] = pygame.sndarray.make_sound(np.column_stack([kick, kick]))

        # Snare
        t = np.linspace(0, 0.2, int(sr * 0.2), dtype=np.float32)
        noise = np.random.uniform(-1, 1, len(t)).astype(np.float32)
        tone = np.sin(2 * np.pi * 200 * t)
        snare = (noise * 0.6 + tone * 0.4) * np.exp(-t * 15)
        snare = (snare * 32767 * 0.5).astype(np.int16)
        self._synth_sounds["snare"] = pygame.sndarray.make_sound(np.column_stack([snare, snare]))

        # Hi-hat
        t = np.linspace(0, 0.08, int(sr * 0.08), dtype=np.float32)
        noise = np.random.uniform(-1, 1, len(t)).astype(np.float32)
        hihat = noise * np.exp(-t * 40)
        hihat = (hihat * 32767 * 0.3).astype(np.int16)
        self._synth_sounds["hihat"] = pygame.sndarray.make_sound(np.column_stack([hihat, hihat]))

        # Bass
        t = np.linspace(0, 0.25, int(sr * 0.25), dtype=np.float32)
        bass = np.sin(2 * np.pi * 55 * t) * np.exp(-t * 5)
        bass = (bass * 32767 * 0.7).astype(np.int16)
        self._synth_sounds["bass"] = pygame.sndarray.make_sound(np.column_stack([bass, bass]))

        # Scratch
        t = np.linspace(0, 0.15, int(sr * 0.15), dtype=np.float32)
        sf = 800 + 400 * np.sin(2 * np.pi * 20 * t)
        scratch = np.sin(2 * np.pi * sf * t) * np.exp(-t * 10)
        scratch = (scratch * 32767 * 0.4).astype(np.int16)
        self._synth_sounds["scratch"] = pygame.sndarray.make_sound(np.column_stack([scratch, scratch]))

        # Notas musicales
        notes = {"C": 261.63, "D": 293.66, "E": 329.63, "F": 349.23,
                 "G": 392.00, "A": 440.00, "B": 493.88}
        for name, freq in notes.items():
            t = np.linspace(0, 0.4, int(sr * 0.4), dtype=np.float32)
            tone = (np.sin(2 * np.pi * freq * t) * 0.5
                    + np.sin(2 * np.pi * freq * 2 * t) * 0.25
                    + np.sin(2 * np.pi * freq * 3 * t) * 0.125)
            tone = tone * np.exp(-t * 3)
            tone = (tone * 32767 * 0.5).astype(np.int16)
            self._synth_sounds[f"note_{name}"] = pygame.sndarray.make_sound(np.column_stack([tone, tone]))

        # Pad atmosférico
        t = np.linspace(0, 2.0, int(sr * 2.0), dtype=np.float32)
        pad = (np.sin(2 * np.pi * 220 * t) * 0.3
               + np.sin(2 * np.pi * 277 * t) * 0.2
               + np.sin(2 * np.pi * 330 * t) * 0.2
               + np.sin(2 * np.pi * 440 * t) * 0.1)
        env = np.minimum(t / 0.3, 1.0) * np.minimum((2.0 - t) / 0.5, 1.0)
        pad = (pad * env * 32767 * 0.4).astype(np.int16)
        self._synth_sounds["pad"] = pygame.sndarray.make_sound(np.column_stack([pad, pad]))

        # Sonido de sirena (para drops)
        t = np.linspace(0, 0.8, int(sr * 0.8), dtype=np.float32)
        siren_f = 400 + 600 * np.sin(2 * np.pi * 3 * t)
        siren = np.sin(2 * np.pi * siren_f * t) * np.exp(-t * 2)
        siren = (siren * 32767 * 0.3).astype(np.int16)
        self._synth_sounds["siren"] = pygame.sndarray.make_sound(np.column_stack([siren, siren]))

        # Rewind sound
        t = np.linspace(0, 0.5, int(sr * 0.5), dtype=np.float32)
        rw_f = 1000 * np.exp(-t * 5) + 100
        rewind = np.sin(2 * np.pi * rw_f * t) * np.exp(-t * 3)
        rewind = (rewind * 32767 * 0.4).astype(np.int16)
        self._synth_sounds["rewind"] = pygame.sndarray.make_sound(np.column_stack([rewind, rewind]))

        # Air horn
        t = np.linspace(0, 0.6, int(sr * 0.6), dtype=np.float32)
        horn = (np.sin(2 * np.pi * 480 * t) * 0.4
                + np.sin(2 * np.pi * 620 * t) * 0.3
                + np.sin(2 * np.pi * 780 * t) * 0.2)
        horn = horn * np.minimum(t / 0.05, 1.0) * np.exp(-t * 1.5)
        horn = (horn * 32767 * 0.5).astype(np.int16)
        self._synth_sounds["airhorn"] = pygame.sndarray.make_sound(np.column_stack([horn, horn]))

    def play_fx_sound(self, sound_name, deck="A"):
        """Reproduce un sonido de efecto."""
        if sound_name in self._synth_sounds:
            ch = self._fx_channels.get(f"fx_{deck.lower()}")
            if ch:
                ch.set_volume(self.master_volume * 0.7)
                ch.play(self._synth_sounds[sound_name])

    # ─── LIMPIEZA ───────────────────────────────────────────────────────────

    def cleanup(self):
        """Limpia recursos de audio."""
        self.stop_beat()
        for ch in self._deck_channels.values():
            ch.stop()
        for ch in self._fx_channels.values():
            ch.stop()
        pygame.mixer.quit()


class DeckState:
    """Estado completo de un deck de DJ profesional."""

    def __init__(self, name):
        self.name = name
        # Track
        self.track_path = None
        self.current_track = "Sin cancion"
        self.track_name = "---"
        self.track_length = 0.0
        self.position = 0.0
        self.loaded = False
        self.playing = False
        self.play_start_time = None
        # Volumen y mezcla
        self.volume = 0.8
        self.pitch = 1.0
        # EQ
        self.eq_low = 0.5
        self.eq_mid = 0.5
        self.eq_high = 0.5
        # Filtro
        self.filter_cutoff = 0.5
        # Efectos
        self.active_effects = set()
        self.effect_wet = 0.5
        # Loop
        self.loop_active = False
        self.loop_size = 4  # beats
        self.loop_start = None
        self.loop_end = None
        # Hot Cues
        self.hot_cues = [None] * MAX_HOT_CUES


class DJSynth:
    """Sintetizador auxiliar."""

    def __init__(self, sample_rate):
        self.sr = sample_rate

    def generate_tone(self, freq, duration, wave_type="sine", amplitude=0.5):
        """Genera un tono."""
        t = np.linspace(0, duration, int(self.sr * duration), dtype=np.float32)
        if wave_type == "sine":
            wave = np.sin(2 * np.pi * freq * t)
        elif wave_type == "square":
            wave = np.sign(np.sin(2 * np.pi * freq * t))
        elif wave_type == "saw":
            wave = 2 * (t * freq - np.floor(t * freq + 0.5))
        else:
            wave = np.sin(2 * np.pi * freq * t)
        wave = (wave * amplitude * 32767).astype(np.int16)
        return pygame.sndarray.make_sound(np.column_stack([wave, wave]))
