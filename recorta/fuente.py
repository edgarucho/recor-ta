"""Obtener material: link de directo (YouTube/Twitch/Kick vía yt-dlp) o archivo local.

Estrategia: primero se baja SOLO el audio (rápido). Después, para cada clip elegido,
se baja únicamente su tramo de video.
"""
import json
import sys
from pathlib import Path

from .util import log, run, ffmpeg_bin, hms


def es_url(entrada: str) -> bool:
    return entrada.startswith("http://") or entrada.startswith("https://")


def _ytdlp():
    return [sys.executable, "-m", "yt_dlp", "--no-warnings", "--no-playlist",
            "--ffmpeg-location", str(Path(ffmpeg_bin()).parent)]


def info(url: str) -> dict:
    p = run(_ytdlp() + ["-J", url])
    d = json.loads(p.stdout)
    return {"titulo": d.get("title"), "canal": d.get("uploader") or d.get("channel"),
            "duracion": d.get("duration"), "url": d.get("webpage_url") or url,
            "en_vivo": d.get("is_live")}


def bajar_audio(entrada: str, tmp: Path, desde=None, hasta=None) -> Path:
    """Devuelve WAV mono 16 kHz del tramo [desde, hasta] (segundos)."""
    wav = tmp / "audio.wav"
    if es_url(entrada):
        cmd = _ytdlp() + ["-f", "bestaudio/best", "-o", str(tmp / "audio_src.%(ext)s")]
        if desde is not None or hasta is not None:
            a = hms(desde or 0)
            b = hms(hasta) if hasta else "inf"
            cmd += ["--download-sections", f"*{a}-{b}"]
        cmd.append(entrada)
        log("Bajando solo el audio…")
        run(cmd)
        src = next(tmp.glob("audio_src.*"))
        offset_in = None  # el tramo ya viene recortado
    else:
        src = Path(entrada)
        offset_in = desde
    cmd = [ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error"]
    if offset_in:
        cmd += ["-ss", str(offset_in)]
    if not es_url(entrada) and hasta:
        cmd += ["-to", str(hasta)]
    cmd += ["-i", str(src), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)]
    run(cmd)
    if src != Path(entrada):
        src.unlink(missing_ok=True)
    return wav


def bajar_chat(url: str, tmp: Path):
    """Chat de repeticiones de YouTube (live_chat). Devuelve lista de tiempos (s) o None."""
    if "youtu" not in url:
        return None
    try:
        run(_ytdlp() + ["--skip-download", "--write-subs", "--sub-langs", "live_chat",
                        "-o", str(tmp / "chat.%(ext)s"), url])
        f = next(tmp.glob("chat*.json"), None)
        if not f:
            return None
        tiempos = []
        for linea in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                d = json.loads(linea)
                ms = d["replayChatItemAction"]["videoOffsetTimeMsec"]
                tiempos.append(int(ms) / 1000)
            except Exception:
                continue
        f.unlink(missing_ok=True)
        log(f"Chat: {len(tiempos)} mensajes")
        return tiempos or None
    except Exception as e:  # el chat es opcional
        log(f"Sin chat ({e})")
        return None


def bajar_tramo_video(entrada: str, inicio: float, fin: float, destino: Path) -> Path:
    """Baja/corta solo el tramo de video que necesita un clip (tiempos absolutos)."""
    margen = 0.5
    a, b = max(0, inicio - margen), fin + margen
    if es_url(entrada):
        for f in destino.parent.glob(destino.stem + ".*"):
            f.unlink()
        run(_ytdlp() + ["-f", "bv*[height<=1080]+ba/b[height<=1080]/b",
                        "--download-sections", f"*{hms(a)}-{hms(b)}",
                        "--force-keyframes-at-cuts", "--merge-output-format", "mp4",
                        "-o", str(destino.with_suffix(".%(ext)s")), entrada])
        return next(destino.parent.glob(destino.stem + ".*"))
    run([ffmpeg_bin(), "-y", "-hide_banner", "-loglevel", "error", "-ss", str(a),
         "-i", entrada, "-t", str(b - a), "-c:v", "copy", "-c:a", "aac",
         str(destino.with_suffix(".mp4"))])
    return destino.with_suffix(".mp4")
