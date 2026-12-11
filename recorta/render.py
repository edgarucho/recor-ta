"""Render del clip vertical con NVENC (o x264 si no hay NVIDIA)."""
from pathlib import Path

from . import almacen, layout, subs
from .util import ffmpeg_bin, run, tiene_nvenc, log

_NVENC = None


def _codec():
    global _NVENC
    if _NVENC is None:
        _NVENC = tiene_nvenc()
        log("Codificador: " + ("NVENC (GPU)" if _NVENC else "x264 (CPU)"))
    if _NVENC:
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr",
                "-cq", "20", "-b:v", "0", "-maxrate", "16M", "-bufsize", "32M"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "20"]


def render(clip_id: str) -> Path:
    c = almacen.obtener(clip_id)
    d = almacen.carpeta(clip_id)
    fuente = d / c["fuente"]
    if not fuente.exists():
        raise FileNotFoundError(f"El clip {clip_id} ya no tiene su video fuente.")
    if not c.get("layout"):
        c = almacen.actualizar(clip_id, layout=layout.detectar(fuente))
    lay = c["layout"]
    dur = c["fin"] - c["inicio"]
    ass = subs.generar(c["palabras"], c.get("gancho", ""), dur,
                       con_camara=lay["modo"] == "camara",
                       gancho_hasta=c.get("gancho_seg"))
    (d / "subs.ass").write_text(ass, encoding="utf-8")
    salida = d / "clip.mp4"
    cmd = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error",
           "-ss", f"{c['desfase']:.3f}", "-i", c["fuente"], "-t", f"{dur:.3f}",
           "-filter_complex", layout.filtro(lay, "subs.ass"),
           "-map", "[v]", "-map", "0:a?",
           *_codec(), "-pix_fmt", "yuv420p",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k",
           "-ar", "48000", "-movflags", "+faststart", "clip.mp4"]
    run(cmd, cwd=d)  # cwd: evita problemas de rutas de Windows en el filtro ass
    (d / "subs.ass").unlink(missing_ok=True)
    log(f"Listo: {salida}")
    return salida
