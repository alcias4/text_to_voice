from dataclasses import dataclass
import math
import re

STYLES = {
    "normal": {"gain": 1.0, "pause": 0.3},
    "grito": {"gain": 1.8, "pause": 0.5},
    "drama": {"gain": 0.9, "pause": 0.8},
    "susurro": {"gain": 0.35, "pause": 0.5},
    "curiosidad": {"gain": 1.15, "pause": 0.4},
}

@dataclass(frozen=True)
class Instruction:
    style: str
    content: str | float


def split_text(text: str, max_chars: int = 350) -> list[str]:
    """Bound each synthesis call, preferring punctuation and word boundaries."""
    if max_chars < 1:
        raise ValueError("El tamaño de fragmento debe ser positivo.")
    text = re.sub(r"\s+", " ", text).strip()
    parts = []
    while len(text) > max_chars:
        head = text[:max_chars + 1]
        candidates = [m.end() for m in re.finditer(r"[.!?;:…](?=\s|$)", head[:max_chars]) if m.end() >= max_chars // 3]
        cut = candidates[-1] if candidates else head.rfind(" ")
        if cut <= 0:
            cut = max_chars
        parts.append(text[:cut].strip())
        text = text[cut:].lstrip()
    if text:
        parts.append(text)
    return parts


def parse_script(text: str, tagged: bool = False, default_style: str = "normal", max_chars: int = 350) -> list[Instruction]:
    if default_style not in STYLES:
        raise ValueError("Estilo desconocido.")
    result = []
    def add_speech(style, content):
        result.extend(Instruction(style, p) for p in split_text(content, max_chars))
    if not tagged:
        # Keep paragraph boundaries but do not turn every wrapped line into a new pause.
        for paragraph in re.split(r"\n\s*\n", text.strip()):
            add_speech(default_style, paragraph)
    else:
        for number, line in enumerate(text.lstrip("\ufeff").splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            if not line.startswith("[") or "]" not in line:
                raise ValueError(f"Línea {number}: falta una etiqueta válida.")
            tag, content = line[1:].split("]", 1)
            tag, content = tag.strip().lower(), content.strip()
            if tag.startswith("pausa:"):
                try:
                    seconds = float(tag.split(":", 1)[1])
                except ValueError:
                    raise ValueError(f"Línea {number}: pausa inválida.") from None
                if not math.isfinite(seconds) or not 0 <= seconds <= 60 or content:
                    raise ValueError(f"Línea {number}: pausa inválida (0–60 s, sin texto).")
                result.append(Instruction("pausa", seconds))
            elif tag in STYLES:
                if not content:
                    raise ValueError(f"Línea {number}: falta el texto.")
                add_speech(tag, content)
            else:
                raise ValueError(f"Línea {number}: etiqueta desconocida: {tag}")
    if not any(i.style != "pausa" for i in result):
        raise ValueError("El texto debe contener narración.")
    return result


def stats(text: str, tagged: bool = False) -> tuple[int, int, int, int]:
    spoken = re.sub(r"(?m)^\s*\[[^\]\n]+\]\s*", "", text) if tagged else text
    words = len(spoken.split())
    return len(text), words, len(text.splitlines()), round(words / 145 * 60)


def duration_label(seconds: float) -> str:
    h, rem = divmod(round(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02}:{m:02}:{s:02}"
