import json
import shutil
import subprocess
import sys
from pathlib import Path


def log(msg: str) -> None:
    import os
    import time
    print(f"[RECOR-TA] {msg}", flush=True)
    try:
        d = Path(os.environ.get("RECORTA_HOME", Path.home() / "RECOR-TA"))
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "registro.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n")
    except OSError:
        pass


def run(cmd, cwd=None, check=True):
    log(" ".join(str(c) for c in cmd)[:300])
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        sys.stderr.write(p.stderr[-4000:])
        raise RuntimeError(f"Falló: {cmd[0]} (código {p.returncode})")
    return p


_LOCAL = Path(__file__).resolve().parent.parent / "ffmpeg" / "bin"


def _bin(nombre: str) -> str:
    exe = nombre + (".exe" if sys.platform == "win32" else "")
    if (_LOCAL / exe).exists():  # copia portátil que baja instalar.ps1
        return str(_LOCAL / exe)
    b = shutil.which(nombre)
    if not b:
        raise RuntimeError(f"No encuentro {nombre}. Corre instalar.ps1.")
    return b


def ffmpeg_bin() -> str:
    return _bin("ffmpeg")


def ffprobe_json(path) -> dict:
    p = run([_bin("ffprobe"),"-v", "error", "-print_format", "json", "-show_streams",
             "-show_format", path])
    return json.loads(p.stdout)


def tiene_nvenc() -> bool:
    try:
        p = subprocess.run([ffmpeg_bin(), "-hide_banner", "-encoders"],
                           capture_output=True, text=True)
        if "h264_nvenc" not in p.stdout:
            return False
        # prueba real: algunos ffmpeg listan nvenc sin GPU disponible
        t = subprocess.run([ffmpeg_bin(), "-hide_banner", "-f", "lavfi", "-i",
                            "color=black:s=256x256:d=0.1", "-c:v", "h264_nvenc",
                            "-f", "null", "-"], capture_output=True, text=True)
        return t.returncode == 0
    except Exception:
        return False


def hms(seg: float) -> str:
    seg = max(0.0, seg)
    h = int(seg // 3600)
    m = int(seg % 3600 // 60)
    s = seg % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def parse_tiempo(txt):
    """'1:02:03', '62:03', '3723' -> segundos."""
    if txt is None or txt == "":
        return None
    partes = [float(x) for x in str(txt).split(":")]
    seg = 0.0
    for p in partes:
        seg = seg * 60 + p
    return seg


def guardar_json(path: Path, data) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
