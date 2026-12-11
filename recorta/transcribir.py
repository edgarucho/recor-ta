"""Transcripción local con faster-whisper (CUDA en la RTX 3080, CPU como respaldo)."""
import os
import sys
from pathlib import Path

from .util import log


def _dlls_cuda():
    """En Windows, las DLL de cuBLAS/cuDNN vienen en los paquetes pip nvidia-*."""
    if sys.platform != "win32":
        return
    for sp in sys.path:
        base = Path(sp) / "nvidia"
        if base.is_dir():
            for b in base.glob("*/bin"):
                os.add_dll_directory(str(b))
                os.environ["PATH"] = str(b) + os.pathsep + os.environ.get("PATH", "")


_dlls_cuda()
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")


def transcribir(wav: Path, modelo: str = "large-v3", idioma=None):
    """Devuelve lista de segmentos: {inicio, fin, texto, palabras:[{w, a, b}]}"""
    from faster_whisper import WhisperModel

    try:
        m = WhisperModel(modelo, device="cuda", compute_type="float16")
        log(f"Whisper {modelo} en GPU")
    except Exception as e:
        log(f"Sin CUDA ({e}); uso CPU con modelo small")
        m = WhisperModel("small" if modelo.startswith("large") else modelo,
                         device="cpu", compute_type="int8")
    segs, inf = m.transcribe(str(wav), language=idioma, word_timestamps=True,
                             vad_filter=True, beam_size=5)
    out = []
    for s in segs:
        palabras = [{"w": w.word.strip(), "a": float(w.start), "b": float(w.end)}
                    for w in (s.words or []) if w.word.strip()]
        out.append({"inicio": float(s.start), "fin": float(s.end),
                    "texto": s.text.strip(), "palabras": palabras})
    log(f"Transcripción: {len(out)} segmentos, idioma {inf.language}")
    return out
