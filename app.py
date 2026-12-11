from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import streamlit as st

from voice_studio.audio import convert_audio, wav_info
from voice_studio.engine import load_tts, render_wav
from voice_studio.script import STYLES, duration_label, parse_script, stats
from voice_studio.voices import MODELS, VOICES

st.set_page_config(page_title="Dudascopio Voice Studio", page_icon="🎙️", layout="wide", initial_sidebar_state="collapsed")

# Minimal static CSS; no user content is interpolated into HTML.
st.markdown("""
<style>
.block-container {max-width: 1280px; padding-top: 2rem; padding-bottom: 2rem;}
.brand {display:flex;align-items:center;gap:12px;margin-bottom:22px;}
.brand-icon {display:grid;place-items:center;width:44px;height:44px;background:#6366F1;border-radius:12px;color:white;flex-shrink:0;}
.brand-name {font-size:21px;font-weight:700;letter-spacing:-.04em;line-height:1.1;}
.brand-sub {font-size:10px;letter-spacing:.19em;color:#94A3B8;margin-top:5px;}
.hero {text-align:center;padding:12px 0 24px;}
.hero h1 {font-size:clamp(26px,4vw,40px);letter-spacing:-.045em;margin:0;padding:0;line-height:1.2;}
.hero p {color:#94A3B8;margin:10px 0 0;font-size:15px;}
.hero-meta {color:#A5B4FC;font-size:12px;margin-top:14px;letter-spacing:.015em;}
.st-key-editor_panel, .st-key-voice_panel, .st-key-result_panel {background:#111827; border:1px solid #263244 !important;border-radius:12px; padding:20px;}
[data-testid="stMetricValue"] {font-family:'JetBrains Mono',monospace;font-size:clamp(17px,2vw,24px);}
[data-testid="stMetricLabel"] {color:#94A3B8;}
[data-testid="stTextArea"] textarea {line-height:1.65;}
.footer {text-align:center;color:#94A3B8;font-size:12px;padding:12px 0;}
@media(max-width:640px) {.block-container {padding:1rem;} .st-key-editor_panel,.st-key-voice_panel,.st-key-result_panel {padding:12px;}}
</style>
<div class="brand"><div class="brand-icon"><svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M3 10v4 M7 6v12 M12 3v18 M17 7v10 M21 10v4"/></svg></div><div><div class="brand-name">Dudascopio</div><div class="brand-sub">VOICE STUDIO</div></div></div>
<div class="hero"><h1>Convierte tus ideas en voz.</h1><p>Tu estudio de narración en español e inglés, impulsado por Phonon.</p><div class="hero-meta">Sin límite de texto &nbsp;·&nbsp; Procesamiento por fragmentos &nbsp;·&nbsp; WAV / FLAC / MP3</div></div>
""", unsafe_allow_html=True)

# Cloud credentials: optional, never displayed or logged explicitly.
try:
    token = st.secrets.get("HF_TOKEN")
    if token and token != "hf_REEMPLAZAR":
        os.environ.setdefault("HF_TOKEN", str(token))
except Exception:
    pass

@st.cache_resource
def generation_gate():
    return Lock()

@st.cache_resource(max_entries=2, show_spinner=False)
def cached_model(model, lang):
    return load_tts(model, lang)

if "editor" not in st.session_state:
    st.session_state.editor = ""
if "result" not in st.session_state:
    st.session_state.result = None


def import_script():
    uploaded = st.session_state.get("upload_script")
    if uploaded is not None:
        try:
            st.session_state.editor = uploaded.getvalue().decode("utf-8-sig")
            st.session_state.import_error = ""
        except UnicodeDecodeError:
            st.session_state.import_error = "El TXT debe estar guardado en UTF-8."


def clear_editor():
    st.session_state.editor = ""


def example_script():
    st.session_state.editor = (Path(__file__).parent / "examples" / "guion.txt").read_text(encoding="utf-8")
    st.session_state.mode = "Guion con etiquetas"

left, right = st.columns([7, 4], gap="large")
with left:
    with st.container(border=True, key="editor_panel"):
        st.subheader("Tu texto", anchor=False)
        st.caption("Escribe, pega o importa un guion completo. No hay un máximo fijo de caracteres en el editor.")
        st.radio("Modo de narración", ["Texto normal", "Guion con etiquetas"], horizontal=True, key="mode")
        tagged = st.session_state.mode == "Guion con etiquetas"
        with st.expander("Importar TXT / ver ejemplo"):
            st.file_uploader("Guion en UTF-8", type=["txt"], key="upload_script", on_change=import_script)
            st.button("Cargar guion de ejemplo", key="example", on_click=example_script)
            if st.session_state.get("import_error"):
                st.error(st.session_state.import_error)
        text = st.text_area("Editor de texto", key="editor", height=350, max_chars=None, placeholder="Escribe o pega aquí tu guion completo…", label_visibility="collapsed")
        st.button("Limpiar texto", on_click=clear_editor, icon=":material/delete_outline:")
        chars, words, lines, seconds = stats(text, tagged)
        metrics = st.columns(4)
        for col, label, value in zip(metrics, ["Caracteres", "Palabras", "Líneas", "Tiempo aprox."], [f"{chars:,}".replace(",", "."), f"{words:,}".replace(",", "."), lines, duration_label(seconds)]):
            col.metric(label, value)
        st.caption("Contador al confirmar el texto (Ctrl+Enter o salir del campo). Estimación a 145 palabras/min, sin pausas ni ajuste de velocidad.")
        if tagged:
            with st.expander("Cómo escribir las etiquetas"):
                st.code("[normal] Una frase.\n[curiosidad] ¿Sabías que...?\n[drama] Una revelación.\n[susurro] Un secreto.\n[grito] ¡Increíble!\n[pausa:0.4]", language=None)
                st.caption("Una etiqueta por línea. Las pausas explícitas se suman a las automáticas. Los estilos ajustan volumen y silencio; no son emociones sintetizadas nativamente.")

with right:
    with st.container(border=True, key="voice_panel"):
        st.subheader("Configuración de voz", anchor=False)
        lang = st.selectbox("Idioma", list(VOICES), format_func=lambda x: {"es": "Español", "en": "English"}[x])
        accent = st.selectbox("Acento / categoría", list(VOICES[lang]), key=f"accent_{lang}")
        gender = st.selectbox("Género", list(VOICES[lang][accent]), format_func=str.capitalize, key=f"gender_{lang}_{accent}")
        names = VOICES[lang][accent][gender]
        voice = st.selectbox("Voz", names, index=names.index("Nico") if "Nico" in names else 0, key=f"voice_{lang}_{accent}_{gender}")
        model_name = st.selectbox("Modelo", list(MODELS[lang]), key=f"model_{lang}")
        model = MODELS[lang][model_name]
        if "40m" in model:
            st.caption("Phonon 40M: licencia CC BY-NC 4.0. Requiere aceptar condiciones en Hugging Face.")
        speed = st.slider("Ajuste de duración", -0.5, 0.5, 0.0, 0.05, help="Negativo = más rápido; positivo = más lento.")
        if not tagged:
            default_style = st.selectbox("Estilo", list(STYLES), format_func=str.capitalize)
        else:
            default_style = "normal"
        fmt = st.radio("Formato de exportación", ["WAV", "FLAC", "MP3"], horizontal=True)
        bitrate = st.selectbox("Bitrate MP3", ["32k", "40k", "48k", "64k", "96k", "128k", "160k"], index=3) if fmt == "MP3" else "64k"
        compression = st.slider("Compresión FLAC", 0, 12, 12) if fmt == "FLAC" else 12
        with st.expander("Ajustes avanzados"):
            chunk_chars = st.slider("Caracteres por fragmento", 100, 600, 350, 50, help="Tamaño interno, no limita el texto total.")
            st.caption("Salida WAV mono PCM16 a frecuencia nativa. MP3 mono a 24 kHz. FLAC conserva el PCM original.")
            st.caption(f"FFmpeg: {'disponible' if shutil.which('ffmpeg') else 'no encontrado'}")
        generate = st.button("Generar audio", type="primary", icon=":material/graphic_eq:", use_container_width=True, disabled=not text.strip())

if generate:
    try:
        instructions = parse_script(text, tagged=tagged, default_style=default_style, max_chars=chunk_chars)
        if fmt != "WAV" and not shutil.which("ffmpeg"):
            raise RuntimeError("FFmpeg no está instalado. Elige WAV o instala FFmpeg.")
        # Serialize all model use on the server. Reject simultaneous jobs instead of growing an unbounded queue.
        gate = generation_gate()
        if not gate.acquire(blocking=False):
            st.warning("El motor está ocupado con otra generación. Intenta de nuevo cuando esté libre.")
        else:
            try:
                with st.status("Preparando modelo y voz…", expanded=True) as status:
                    bar = st.progress(0.0, text="Cargando modelo…")
                    detail = st.empty()
                    start = time.monotonic()
                    tts = cached_model(model, lang)
                    def report(done, total, style):
                        elapsed = time.monotonic() - start
                        bar.progress(done / total, text=f"Fragmento {done} de {total} · {done / total:.0%}")
                        detail.caption(f"Estilo: {style} · Transcurrido: {duration_label(elapsed)}")
                    with TemporaryDirectory(prefix="dudascopio-job-") as tmp:
                        wav = Path(tmp) / "documental.wav"
                        render_wav(tts, instructions, wav, voice, speed, report)
                        duration, rate = wav_info(wav)
                        status.update(label="Preparando archivo de descarga…")
                        out = wav if fmt == "WAV" else convert_audio(wav, wav.with_suffix(f".{fmt.lower()}"), bitrate, compression)
                        data = out.read_bytes()
                        st.session_state.result = dict(data=data, filename=out.name, fmt=fmt, duration=duration, rate=24000 if fmt == "MP3" else rate, voice=voice, lang=lang, model=model_name, elapsed=time.monotonic()-start, parts=len(instructions))
                    status.update(label="Audio generado correctamente", state="complete", expanded=False)
            finally:
                gate.release()
    except Exception as exc:
        # Avoid printing credentials or full server internals into the public interface.
        message = str(exc)
        secret = os.environ.get("HF_TOKEN")
        if secret:
            message = message.replace(secret, "[TOKEN OCULTO]")
        st.error(f"No se pudo generar el audio: {message[:1500]}")
        st.caption("Verifica el modelo, el acceso a Hugging Face, la voz, FFmpeg y las etiquetas del guion.")

with st.container(border=True, key="result_panel"):
    st.subheader("Audio generado", anchor=False)
    result = st.session_state.result
    if result is None:
        st.caption("Tu audio aparecerá aquí cuando completes la primera generación.")
    else:
        st.caption(f"{result['voice']} · {result['model']} · {result['fmt']} · Último audio generado")
        mime = {"WAV": "audio/wav", "MP3": "audio/mpeg", "FLAC": "audio/flac"}[result["fmt"]]
        st.audio(result["data"], format=mime)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Duración", duration_label(result["duration"]))
        c2.metric("Frecuencia", f"{result['rate']/1000:g} kHz")
        c3.metric("Tamaño", f"{len(result['data']) / 1_000_000:.2f} MB")
        c4.metric("Generación", duration_label(result["elapsed"]))
        st.download_button(f"Descargar {result['fmt']}", data=result["data"], file_name=result["filename"], mime=mime, icon=":material/download:", use_container_width=True)
        def clear_result():
            st.session_state.result = None
        st.button("Eliminar audio de esta sesión", on_click=clear_result)

st.markdown('<div class="footer">Dudascopio Voice Studio · Phonon TTS · Python + Streamlit</div>', unsafe_allow_html=True)
