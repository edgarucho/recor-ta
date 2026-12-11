"""Subtítulos ASS: grupos de 1 a 3 palabras, palabra activa en amarillo,
y gancho en caja blanca con letras negras."""
import re

FUENTE = "Arial Black"
AMARILLO = "&H0000FFFF&"  # BGR
BLANCO = "&H00FFFFFF&"


def _t(seg: float) -> str:
    seg = max(0.0, seg)
    h = int(seg // 3600)
    m = int(seg % 3600 // 60)
    s = seg % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _limpia(w: str) -> str:
    w = w.replace("{", "").replace("}", "").replace("\\", "")
    return w.upper()


def _envolver(texto: str, ancho: int = 20) -> str:
    lineas, actual = [], ""
    for p in texto.split():
        if actual and len(actual) + 1 + len(p) > ancho:
            lineas.append(actual)
            actual = p
        else:
            actual = f"{actual} {p}".strip()
    if actual:
        lineas.append(actual)
    return r"\N".join(lineas)


def agrupar(palabras, maximo: int = 3):
    """Corta en grupos de 1-3 palabras; respeta pausas y signos."""
    grupos, g = [], []
    for i, p in enumerate(palabras):
        g.append(p)
        sig = palabras[i + 1] if i + 1 < len(palabras) else None
        pausa = sig is None or sig["a"] - p["b"] > 0.35
        signo = bool(re.search(r"[.,!?…]$", p["w"]))
        if len(g) >= maximo or pausa or signo or len("".join(x["w"] for x in g)) > 14:
            grupos.append(g)
            g = []
    if g:
        grupos.append(g)
    return grupos


def generar(palabras, gancho: str, duracion: float, con_camara: bool,
            gancho_hasta=None) -> str:
    """palabras con tiempos relativos al inicio del clip."""
    y_sub = 1300 if con_camara else 1350
    y_gancho = 640 if con_camara else 330
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{FUENTE},92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,7,3,5,60,60,0,1
Style: Gancho,{FUENTE},64,&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,1,0,0,0,100,100,0,0,3,22,0,5,80,80,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    if gancho:
        fin_g = duracion if gancho_hasta is None else min(duracion, gancho_hasta)
        ev.append(f"Dialogue: 2,{_t(0)},{_t(fin_g)},Gancho,,0,0,0,,"
                  f"{{\\pos(540,{y_gancho})}}{_envolver(_limpia(gancho))}")
    for g in agrupar(palabras):
        for k, p in enumerate(g):
            a = p["a"]
            b = g[k + 1]["a"] if k + 1 < len(g) else p["b"]
            if k == len(g) - 1:
                b = max(b, p["b"]) + 0.12
            if b <= a:
                continue
            partes = []
            for m, q in enumerate(g):
                color = AMARILLO if m == k else BLANCO
                partes.append(f"{{\\c{color}}}{_limpia(q['w'])}")
            ev.append(f"Dialogue: 1,{_t(a)},{_t(min(b, duracion))},Sub,,0,0,0,,"
                      f"{{\\pos(540,{y_sub})}}" + " ".join(partes))
    return cab + "\n".join(ev) + "\n"
