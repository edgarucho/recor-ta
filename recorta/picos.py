"""Detectar los mejores momentos: picos de volumen, gritos/risas, palabras de reacción y chat.

Se prefieren ventanas que empiezan y terminan en frase completa, para que el clip se
entienda sin contexto.
"""
import re
import wave
from pathlib import Path

import numpy as np

PASO = 0.5  # segundos por cuadro de análisis

REACCION = [
    r"ja(ja)+", r"je(je)+", r"no mames", r"no manches", r"qu[eé] (pedo|onda|fue)",
    r"wey", r"g[üu]ey", r"ay no", r"no no no", r"dios m[ií]o", r"what", r"wtf",
    r"oh my god", r"bro", r"lol", r"lmao", r"no way", r"hol[ae]", r"aaa+", r"ahh+",
    r"noo+", r"s[ií]+ ?s[ií]+", r"gol+", r"te lo juro", r"en serio", r"incre[ií]ble",
    r"brutal", r"chingad", r"verga", r"puta", r"cabr[oó]n", r"perd[ií]", r"gan[eé]",
]
RE_REACCION = re.compile("|".join(REACCION), re.IGNORECASE)
CONECTORES = ("y ", "pero ", "entonces ", "porque ", "o sea ", "eso ", "así que ",
              "and ", "but ", "so ", "because ", "that ")


def energia(wav: Path) -> np.ndarray:
    """dB RMS por cuadro de PASO segundos."""
    with wave.open(str(wav), "rb") as w:
        sr = w.getframerate()
        datos = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    n = int(sr * PASO)
    k = len(datos) // n
    if k == 0:
        return np.zeros(1)
    x = datos[: k * n].astype(np.float32).reshape(k, n) / 32768.0
    rms = np.sqrt((x ** 2).mean(axis=1) + 1e-10)
    return 20 * np.log10(rms)


def _z_local(v: np.ndarray, ventana: int) -> np.ndarray:
    """Qué tan arriba está cada cuadro respecto a su entorno (robusto)."""
    if len(v) < 3:
        return np.zeros_like(v)
    pad = ventana // 2
    vp = np.pad(v, pad, mode="edge")
    from numpy.lib.stride_tricks import sliding_window_view
    win = sliding_window_view(vp, ventana)[: len(v)]
    med = np.median(win, axis=1)
    mad = np.median(np.abs(win - med[:, None]), axis=1) + 1.0
    return (v - med) / mad


def curva_interes(wav: Path, segmentos, chat=None, offset=0.0) -> np.ndarray:
    db = energia(wav)
    n = len(db)
    z = np.clip(_z_local(db, int(90 / PASO) | 1), -2, 6)
    # gritos: volumen alto sostenido
    grito = np.convolve((z > 2.0).astype(float), np.ones(4) / 4, mode="same") * 2
    score = z + grito
    # palabras de reacción, exclamaciones y ritmo de habla
    habla = np.zeros(n)
    for s in segmentos:
        for p in s["palabras"]:
            i = int(p["a"] / PASO)
            if 0 <= i < n:
                habla[i] += 1
                if RE_REACCION.search(p["w"]):
                    score[max(0, i - 1): i + 3] += 2.5
                if "!" in p["w"] or "¡" in p["w"]:
                    score[i: i + 2] += 1.0
        if RE_REACCION.search(s["texto"]):
            a, b = int(s["inicio"] / PASO), int(s["fin"] / PASO)
            score[a:b + 1] += 0.6
    score += np.clip(np.convolve(habla, np.ones(6), mode="same") / 6, 0, 3) * 0.4
    # chat: ráfagas de mensajes
    if chat:
        c = np.zeros(n)
        for t in chat:
            i = int((t - offset) / PASO)
            if 0 <= i < n:
                c[i] += 1
        c = np.convolve(c, np.ones(10), mode="same")
        score += np.clip(_z_local(c, int(120 / PASO) | 1), 0, 6) * 0.8
    return score


def _frase_cerrada(texto: str) -> bool:
    return texto.rstrip().endswith((".", "!", "?", "…", "¡", "¿")) or len(texto) < 2


def candidatos(segmentos, score, duracion_obj: float):
    """Ventanas alineadas a frases con duración cercana a la pedida."""
    out = []
    lo, hi = duracion_obj * 0.88, duracion_obj * 1.15
    for i, s in enumerate(segmentos):
        inicio = s["inicio"]
        j = i
        while j < len(segmentos) and segmentos[j]["fin"] - inicio < lo:
            j += 1
        if j >= len(segmentos):
            break
        fin = segmentos[j]["fin"]
        if fin - inicio > hi:
            fin = inicio + duracion_obj
        a, b = int(inicio / PASO), int(fin / PASO)
        tramo = score[a:b] if b > a else score[a:a + 1]
        if len(tramo) == 0:
            continue
        top = np.sort(tramo)[-max(3, len(tramo) // 4):]
        puntos = float(top.mean())
        # se entiende sin contexto: arranca tras frase cerrada y no con conector
        previo = segmentos[i - 1]["texto"] if i > 0 else "."
        if not _frase_cerrada(previo):
            puntos -= 0.8
        if s["texto"].lower().startswith(CONECTORES):
            puntos -= 0.7
        # el pico no debe caer en los últimos 2 s (se corta el remate)
        if len(tramo) > 8 and int(np.argmax(tramo)) > len(tramo) - 4:
            fin = min(fin + 2.0, inicio + hi)
            puntos -= 0.2
        palabras = sum(len(x["palabras"]) for x in segmentos[i:j + 1])
        if palabras < duracion_obj * 0.8:  # mucho silencio
            puntos -= 1.0
        texto = " ".join(x["texto"] for x in segmentos[i:j + 1])
        out.append({"inicio": inicio, "fin": fin, "puntaje": round(puntos, 3),
                    "texto": texto, "seg_i": i, "seg_j": j})
    return out


def elegir(cands, n: int, separacion: float = 20.0, excluir=()):
    elegidos = []
    for c in sorted(cands, key=lambda c: c["puntaje"], reverse=True):
        choca = any(c["inicio"] < e["fin"] + separacion and c["fin"] > e["inicio"] - separacion
                    for e in list(elegidos) + list(excluir))
        if not choca:
            elegidos.append(c)
        if len(elegidos) >= n:
            break
    return sorted(elegidos, key=lambda c: c["inicio"])


def gancho_heuristico(texto: str) -> str:
    """Gancho corto si no hay LLM local: la frase más exclamativa del tramo."""
    frases = [f.strip(" ,") for f in re.split(r"(?<=[.!?¡¿…])\s+", texto) if f.strip()]
    if not frases:
        return ""
    def peso(f):
        return (("!" in f) * 3 + ("?" in f) * 2 + bool(RE_REACCION.search(f)) * 2
                - abs(len(f.split()) - 6) * 0.3)
    mejor = max(frases, key=peso)
    palabras = mejor.strip("¡!¿?.… ").split()
    return " ".join(palabras[:9]).upper()
