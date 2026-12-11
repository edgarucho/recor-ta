"""Detecta la cámara del streamer y arma el acomodo vertical 9:16.

- Con cámara: cámara arriba (1080x640) y juego abajo (1080x1280).
- Sin cámara (o si la cara ocupa casi toda la imagen): pantalla completa 9:16.
"""
from pathlib import Path

import cv2
import numpy as np

W, H = 1080, 1920
ALTO_CAM = 640
ALTO_JUEGO = H - ALTO_CAM


def _caras(frame, cascada):
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    esc = 640 / g.shape[1]
    g = cv2.resize(g, (640, int(g.shape[0] * esc)))
    g = cv2.equalizeHist(g)
    cs = cascada.detectMultiScale(g, scaleFactor=1.1, minNeighbors=6, minSize=(24, 24))
    return [tuple(int(v / esc) for v in c) for c in cs]


def detectar(video: Path, muestras: int = 16) -> dict:
    cap = cv2.VideoCapture(str(video))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    caras, vistos = [], 0
    xml = Path(getattr(getattr(cv2, "data", None), "haarcascades", "")) / \
        "haarcascade_frontalface_default.xml"
    if not xml.exists():  # OpenCV 5 ya no lo trae: usar pantalla completa
        cap.release()
        return {"w": fw, "h": fh, "modo": "completo", "cx": fw / 2}
    cascada = cv2.CascadeClassifier(str(xml))
    for k in range(muestras):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(total * (k + 0.5) / muestras))
        ok, fr = cap.read()
        if not ok:
            continue
        vistos += 1
        caras += _caras(fr, cascada)
    cap.release()
    base = {"w": fw, "h": fh}
    if not caras or vistos == 0:
        return {**base, "modo": "completo", "cx": fw / 2}
    # agrupar caras por posición; la cámara es la que aparece seguido en el mismo sitio
    arr = np.array(caras, dtype=float)
    centros = arr[:, :2] + arr[:, 2:] / 2
    mejor, grupo = None, []
    for c in centros:
        cerca = np.linalg.norm(centros - c, axis=1) < fw * 0.08
        if cerca.sum() > len(grupo):
            grupo, mejor = arr[cerca], c
    if len(grupo) < max(2, vistos * 0.35):
        return {**base, "modo": "completo", "cx": fw / 2}
    x, y, w, h = np.median(grupo, axis=0)
    cx, cy = mejor
    if h > fh * 0.30:  # cara grande: es plano de cámara, no recuadro
        return {**base, "modo": "completo", "cx": float(cx)}
    # recuadro de cámara alrededor de la cara con la proporción del panel superior
    asp = W / ALTO_CAM
    ch = min(fh, h * 2.6)
    cw = min(fw, ch * asp)
    ch = cw / asp
    x0 = float(np.clip(cx - cw / 2, 0, fw - cw))
    y0 = float(np.clip(cy - ch * 0.45, 0, fh - ch))
    return {**base, "modo": "camara", "cam": [x0, y0, cw, ch], "cx": fw / 2}


def filtro(lay: dict, ass_nombre: str = "subs.ass") -> str:
    fw, fh = lay["w"], lay["h"]
    par = lambda v: int(v) // 2 * 2
    if lay["modo"] == "camara":
        x0, y0, cw, ch = lay["cam"]
        gw = min(fw, fh * W / ALTO_JUEGO)
        gx = (fw - gw) / 2
        return (f"[0:v]split=2[a][b];"
                f"[a]crop={par(cw)}:{par(ch)}:{par(x0)}:{par(y0)},scale={W}:{ALTO_CAM}:flags=lanczos,setsar=1[t];"
                f"[b]crop={par(gw)}:{par(fh)}:{par(gx)}:0,scale={W}:{ALTO_JUEGO}:flags=lanczos,setsar=1[g];"
                f"[t][g]vstack=inputs=2,fps=30,ass={ass_nombre}[v]")
    cw = min(fw, fh * W / H)
    x0 = float(np.clip(lay.get("cx", fw / 2) - cw / 2, 0, fw - cw))
    return (f"[0:v]crop={par(cw)}:{par(fh)}:{par(x0)}:0,scale={W}:{H}:flags=lanczos,"
            f"setsar=1,fps=30,ass={ass_nombre}[v]")
