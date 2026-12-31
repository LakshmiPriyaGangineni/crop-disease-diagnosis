"""Small offline voice fallback for browsers missing an Indian language voice."""
import ctypes
import io
import re
import subprocess
import sys
import wave
from pathlib import Path
from threading import BoundedSemaphore

# eSpeak NG includes native voice definitions for this subset of the catalogue.
VOICES = frozenset("as bn en gu hi kn kok ml mr ne or pa sd ta te ur".split())
slots = BoundedSemaphore(2)


def synthesize(text, language):
    # eSpeak has global C state. Isolate simultaneous requests and enforce a
    # deadline even on platforms without Unix signals. Never interpret markup.
    if language not in VOICES or not slots.acquire(blocking=False):
        return None
    try:
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), language],
            input=text.encode("utf-8"), capture_output=True, timeout=8, check=True,
        )
        return result.stdout if result.stdout.startswith(b"RIFF") else None
    except (subprocess.SubprocessError, OSError):
        return None
    finally:
        slots.release()


def render(text, language):
    import espeakng_loader

    lib = ctypes.CDLL(espeakng_loader.get_library_path())
    # AUDIO_OUTPUT_SYNCHRONOUS, default buffer, bundled language data.
    rate = lib.espeak_Initialize(2, 0, espeakng_loader.get_data_path().encode(), 0)
    if rate <= 0 or lib.espeak_SetVoiceByName(language.encode("ascii")) != 0:
        raise RuntimeError("Voice unavailable")
    pcm = bytearray()

    @ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)
    def collect(samples, count, events):
        if samples and count:
            pcm.extend(ctypes.string_at(samples, count * 2))
        return int(len(pcm) > rate * 2 * 180)

    lib.espeak_SetSynthCallback(collect)
    # UTF-8 text, no SSML or embedded phoneme commands.
    raw = re.sub(r"[\x00-\x1f<>\[\]]", " ", text).encode("utf-8")
    lib.espeak_Synth.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_uint,
                                  ctypes.c_int, ctypes.c_uint, ctypes.c_uint,
                                  ctypes.c_void_p, ctypes.c_void_p]
    if lib.espeak_Synth(raw, len(raw) + 1, 0, 1, 0, 1, None, None) or not pcm:
        raise RuntimeError("Speech generation failed")
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes(pcm)
    return output.getvalue()


if __name__ == "__main__":
    sys.stdout.buffer.write(render(sys.stdin.buffer.read().decode("utf-8"), sys.argv[1]))
