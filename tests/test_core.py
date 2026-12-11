import shutil
import wave
import numpy as np
import pytest
from voice_studio.script import parse_script, split_text, stats, duration_label, Instruction
from voice_studio.engine import render_wav
from voice_studio.audio import convert_audio, wav_info
from voice_studio.voices import VOICES

class FakeTTS:
    sample_rate = 24000
    def synth(self, text, **kwargs):
        return np.full(2400, 0.8, dtype=np.float32)

def test_parse():
    i = parse_script('[normal] Hola.\n[pausa:0.4]\n[grito] Adiós.', True)
    assert i == [Instruction('normal', 'Hola.'), Instruction('pausa', .4), Instruction('grito','Adiós.')]

@pytest.mark.parametrize('text', ['hola', '[inventada] hola','[pausa:nan]', '[pausa:-1]', '[pausa:61]', '[pausa:0.4] texto','[normal]', '[pausa:0.4]'])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_script(text, True)

def test_chunks():
    text = 'Una frase corta. ' * 200
    chunks = split_text(text, 100)
    assert all(0 < len(x) <= 100 for x in chunks)
    assert ' '.join(chunks) == text.strip()
    assert ''.join(split_text('a'*901, 100)) == 'a'*901

def test_stats():
    assert stats('[normal] hola mundo\n[pausa:0.2]', True)[1] == 2
    assert duration_label(3661) == '01:01:01'

def test_catalog():
    assert sum(len(v) for a in VOICES['es'].values() for v in a.values()) == 25
    assert sum(len(v) for a in VOICES['en'].values() for v in a.values()) == 37

def test_audio(tmp_path):
    wav = tmp_path / 'test.wav'
    calls = []
    render_wav(FakeTTS(), parse_script('[normal] Hola\n[pausa:0.2]\n[grito] Adiós', True), wav, 'Nico', progress=lambda *x: calls.append(x))
    with wave.open(str(wav), 'rb') as f:
        assert f.getnchannels() == 1 and f.getsampwidth() == 2
        pcm = np.frombuffer(f.readframes(f.getnframes()), dtype='<i2')
    assert len(calls) == 3
    assert len(pcm) == 28800  # .1+.3+.2+.1+.5 seconds
    assert np.max(np.abs(pcm)) <= round(.98*32767)
    assert np.all(pcm[2400:14400] == 0)
    assert wav_info(wav) == (1.2, 24000)

@pytest.mark.skipif(not shutil.which('ffmpeg'), reason='FFmpeg no instalado')
@pytest.mark.parametrize('ext', ['mp3', 'flac'])
def test_conversion(tmp_path, ext):
    wav = tmp_path / 'test.wav'
    render_wav(FakeTTS(), parse_script('Hola'), wav, 'Nico')
    out = convert_audio(wav, wav.with_suffix('.'+ext))
    assert out.stat().st_size > 0
