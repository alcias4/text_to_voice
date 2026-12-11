"""PTTS synthesis, disk-backed assembly and global peak protection."""
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Callable
import wave
import numpy as np
from .script import Instruction, STYLES


def load_tts(model: str, language: str):
    import ptts
    return ptts.TTS(model, lang=language, quant="q8")


def render_wav(tts, instructions: list[Instruction], output: Path, voice: str, speed: float = 0.0, progress: Callable[[int, int, str], None] | None = None) -> Path:
    """Use float32 scratch data, then scale once globally and write PCM16 in blocks."""
    if not any(i.style != "pausa" for i in instructions):
        raise ValueError("No hay narración.")
    rate = int(tts.sample_rate)
    if rate <= 0:
        raise ValueError("Frecuencia de muestreo inválida.")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    peak = 0.0
    block = 65536
    with TemporaryDirectory(prefix="dudascopio-render-") as tmp:
        raw = Path(tmp) / "audio.f32"
        with raw.open("wb") as f:
            def silence(seconds):
                remaining = round(rate * seconds)
                while remaining:
                    count = min(block, remaining)
                    f.write(np.zeros(count, dtype="<f4").tobytes())
                    remaining -= count
            for index, inst in enumerate(instructions, 1):
                if inst.style == "pausa":
                    silence(float(inst.content))
                else:
                    cfg = STYLES[inst.style]
                    kwargs = {"voice": voice}
                    if speed:
                        kwargs["conditions"] = {"duration_delta": float(speed)}
                    audio = np.asarray(tts.synth(str(inst.content), **kwargs), dtype=np.float32)
                    if audio.ndim != 1 or not audio.size or not np.isfinite(audio).all():
                        raise ValueError(f"Audio inválido en fragmento {index}.")
                    audio = audio * cfg["gain"]
                    peak = max(peak, float(np.max(np.abs(audio))))
                    f.write(audio.astype("<f4", copy=False).tobytes())
                    silence(cfg["pause"])
                if progress:
                    progress(index, len(instructions), inst.style)
        scale = min(1.0, 0.98 / peak) if peak else 1.0
        with raw.open("rb") as f, wave.open(str(output), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(rate)
            while data := f.read(block * 4):
                samples = np.frombuffer(data, dtype="<f4")
                pcm = np.rint(np.clip(samples * scale, -1, 1) * 32767).astype("<i2")
                wav.writeframesraw(pcm.tobytes())
    return output
