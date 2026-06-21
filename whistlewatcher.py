"""
Pressure Cooker Whistle Detector
Listens for cooker whistles via microphone and plays a warning after 3 whistles.

Requirements:
    pip install pyaudio numpy sounddevice
    
    On Linux you may also need:
    sudo apt-get install portaudio19-dev python3-pyaudio
"""

import numpy as np
import sounddevice as sd
import time
import threading
import math

# ─────────────────────────────────────────────
#  CONFIGURATION  (tweak these for your cooker)
# ─────────────────────────────────────────────
SAMPLE_RATE       = 44100   # Hz
BLOCK_SIZE        = 1024    # samples per callback block
WHISTLE_THRESHOLD = 0.02    # RMS amplitude threshold (0.0 – 1.0)
                            # Raise if false positives; lower if whistles are missed
MIN_WHISTLE_DURATION = 0.3  # seconds — ignore sounds shorter than this
COOLDOWN_SECONDS  = 2.5     # seconds to wait before counting the next whistle
TARGET_WHISTLES   = 3       # play warning after this many whistles
# ─────────────────────────────────────────────

class WhistleDetector:
    def __init__(self):
        self.whistle_count     = 0
        self.in_whistle        = False
        self.whistle_start     = 0.0
        self.last_whistle_end  = 0.0
        self.warning_played    = False
        self.lock              = threading.Lock()

    # ── Audio callback (runs in real-time audio thread) ──────────────────────
    def audio_callback(self, indata, frames, time_info, status):
        if status:
            print(f"[Audio status] {status}")

        # Root-mean-square loudness of this block
        rms = math.sqrt(np.mean(indata ** 2))
        now = time.time()

        with self.lock:
            if self.warning_played:
                return  # stop processing after warning

            if rms >= WHISTLE_THRESHOLD:
                if not self.in_whistle:
                    # Rising edge — possible whistle start
                    self.in_whistle    = True
                    self.whistle_start = now
            else:
                if self.in_whistle:
                    # Falling edge — whistle just ended
                    duration = now - self.whistle_start
                    self.in_whistle = False

                    if duration >= MIN_WHISTLE_DURATION:
                        # Respect cooldown to avoid counting one whistle twice
                        if (now - self.last_whistle_end) >= COOLDOWN_SECONDS:
                            self.whistle_count += 1
                            self.last_whistle_end = now
                            print(f"  🎵 Whistle #{self.whistle_count} detected! "
                                  f"(duration: {duration:.2f}s, RMS: {rms:.4f})")

                            if self.whistle_count >= TARGET_WHISTLES:
                                self.warning_played = True
                                # Play warning in a separate thread to not block audio
                                threading.Thread(
                                    target=self.play_warning, daemon=True
                                ).start()

    # ── Generate and play a beeping warning sound ─────────────────────────────
    def play_warning(self):
        print("\n" + "=" * 50)
        print("⚠️  WARNING: 3 WHISTLES DETECTED! Turn off the gas!")
        print("=" * 50 + "\n")

        # Play 5 loud beeps at 880 Hz
        beep_freq   = 880    # Hz
        beep_dur    = 0.4    # seconds per beep
        beep_gap    = 0.15   # seconds between beeps
        amplitude   = 0.8

        t = np.linspace(0, beep_dur, int(SAMPLE_RATE * beep_dur), endpoint=False)
        beep = (amplitude * np.sin(2 * np.pi * beep_freq * t)).astype(np.float32)

        for i in range(5):
            sd.play(beep, samplerate=SAMPLE_RATE)
            sd.wait()
            time.sleep(beep_gap)

    # ── Main listen loop ──────────────────────────────────────────────────────
    def start(self):
        print("=" * 50)
        print(" Pressure Cooker Whistle Detector")
        print("=" * 50)
        print(f" Threshold : {WHISTLE_THRESHOLD} RMS")
        print(f" Cooldown  : {COOLDOWN_SECONDS}s between whistles")
        print(f" Target    : {TARGET_WHISTLES} whistles → warning")
        print(" Listening… (Ctrl+C to quit)")
        print("-" * 50)

        try:
            with sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="float32",
                blocksize=BLOCK_SIZE,
                callback=self.audio_callback,
            ):
                while True:
                    time.sleep(0.1)
                    with self.lock:
                        if self.warning_played:
                            # Give the warning beeps time to finish
                            time.sleep(3)
                            break

        except KeyboardInterrupt:
            print("\n[Stopped by user]")
        except Exception as e:
            print(f"\n[Error] {e}")
            print("Tip: check your microphone permissions and that sounddevice is installed.")


# ─── Entry point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    detector = WhistleDetector()
    detector.start()