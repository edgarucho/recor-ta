"""Registro local de clips (clips.json) en la carpeta de RECOR-TA."""
import os
import shutil
import threading
from pathlib import Path
import json

from .util import guardar_json

_lock = threading.Lock()
ESTADOS = ("revisar", "aprobado", "descartado", "publicado")


def raiz() -> Path:
    r = Path(os.environ.get("RECORTA_HOME", Path.home() / "RECOR-TA"))
    (r / "clips").mkdir(parents=True, exist_ok=True)
    (r / "tmp").mkdir(parents=True, exist_ok=True)
    return r


def _db() -> Path:
    return raiz() / "clips.json"


def cargar() -> list:
    f = _db()
    if not f.exists():
        return []
    return json.loads(f.read_text(encoding="utf-8"))


def guardar(clips: list) -> None:
    guardar_json(_db(), clips)


def carpeta(clip_id: str) -> Path:
    d = raiz() / "clips" / clip_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def obtener(clip_id: str):
    return next((c for c in cargar() if c["id"] == clip_id), None)


def actualizar(clip_id: str, **cambios):
    with _lock:
        clips = cargar()
        for c in clips:
            if c["id"] == clip_id:
                c.update(cambios)
                guardar(clips)
                return c
    raise KeyError(clip_id)


def agregar(clip: dict) -> None:
    with _lock:
        clips = cargar()
        clips.append(clip)
        guardar(clips)


def borrar(clip_id: str) -> None:
    with _lock:
        clips = [c for c in cargar() if c["id"] != clip_id]
        guardar(clips)
    shutil.rmtree(raiz() / "clips" / clip_id, ignore_errors=True)
