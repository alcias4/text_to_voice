from pathlib import Path
import shutil
import subprocess
import wave


def convert_audio(source: Path, output: Path, bitrate: str = "64k", compression: int = 12) -> Path:
    source, output = Path(source), Path(output)
    if source.resolve() == output.resolve():
        raise ValueError("El archivo de salida debe ser diferente del original.")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("No se encontró FFmpeg. Instálalo o selecciona WAV.")
    ext = output.suffix.lower()
    if ext == ".mp3":
        if bitrate not in {"32k", "40k", "48k", "64k", "96k", "128k", "160k"}:
            raise ValueError("Bitrate no válido.")
        args = ["-ac", "1", "-ar", "24000", "-c:a", "libmp3lame", "-b:a", bitrate]
    elif ext == ".flac":
        if not 0 <= compression <= 12:
            raise ValueError("Compresión FLAC: 0–12.")
        args = ["-c:a", "flac", "-compression_level", str(compression)]
    else:
        raise ValueError("Formato de salida no válido.")
    try:
        subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), *args, str(output)], check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"FFmpeg: {exc.stderr.strip()}") from exc
    return output


def wav_info(path: Path) -> tuple[float, int]:
    with wave.open(str(path), "rb") as f:
        return f.getnframes() / f.getframerate(), f.getframerate()
