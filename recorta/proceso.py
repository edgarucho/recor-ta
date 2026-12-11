"""Flujo completo: audio -> transcripción -> picos -> tramos de video -> render."""
import shutil
import time
import uuid
from pathlib import Path

from . import almacen, fuente, gancho, picos, render
from .transcribir import transcribir
from .util import log, parse_tiempo


def procesar(entrada: str, clips: int = 3, duracion: int = 30, desde=None, hasta=None,
             campana: str = "", modelo: str = "large-v3", idioma=None, ollama=None,
             sin_gancho: bool = False, gancho_seg=None, usar_chat: bool = True,
             transcripcion=None, excluir=()) -> list:
    desde_s, hasta_s = parse_tiempo(desde), parse_tiempo(hasta)
    tmp = almacen.raiz() / "tmp" / uuid.uuid4().hex[:8]
    tmp.mkdir(parents=True)
    lote = time.strftime("%Y%m%d-%H%M%S")
    nuevos = []
    try:
        meta = fuente.info(entrada) if fuente.es_url(entrada) else \
            {"titulo": Path(entrada).stem, "canal": "", "url": entrada}
        log(f"Fuente: {meta.get('titulo')} ({meta.get('canal')})")
        wav = fuente.bajar_audio(entrada, tmp, desde_s, hasta_s)
        offset = desde_s or 0.0  # tiempos del audio son relativos a 'desde'
        segs = transcripcion if transcripcion is not None else transcribir(wav, modelo, idioma)
        if not segs:
            raise RuntimeError("No se detectó voz en el tramo.")
        chat = fuente.bajar_chat(entrada, tmp) if (usar_chat and fuente.es_url(entrada)) else None
        curva = picos.curva_interes(wav, segs, chat, offset)
        cands = picos.candidatos(segs, curva, duracion)
        excl = [{"inicio": a - offset, "fin": b - offset} for a, b in excluir]
        elegidos = picos.elegir(cands, clips, excluir=excl)
        log(f"{len(cands)} candidatos, elegidos {len(elegidos)}")
        for n, e in enumerate(elegidos, 1):
            cid = f"{lote}-{n}"
            d = almacen.carpeta(cid)
            ini_abs, fin_abs = e["inicio"] + offset, e["fin"] + offset
            src = fuente.bajar_tramo_video(entrada, ini_abs, fin_abs, d / "fuente")
            desfase = ini_abs - max(0, ini_abs - 0.5)
            palabras = [{"w": p["w"], "a": round(p["a"] - e["inicio"], 3),
                         "b": round(p["b"] - e["inicio"], 3)}
                        for s in segs[e["seg_i"]: e["seg_j"] + 1] for p in s["palabras"]
                        if e["inicio"] - 0.05 <= p["a"] < e["fin"]]
            g = "" if sin_gancho else gancho.generar(e["texto"], ollama)
            clip = {"id": cid, "lote": lote, "campana": campana, "estado": "revisar",
                    "origen": meta, "inicio": ini_abs, "fin": fin_abs, "desfase": desfase,
                    "fuente": src.name, "puntaje": e["puntaje"], "texto": e["texto"],
                    "palabras": palabras, "gancho": g, "gancho_seg": gancho_seg,
                    "creado": time.strftime("%Y-%m-%d %H:%M")}
            almacen.agregar(clip)
            render.render(cid)
            nuevos.append(cid)
        return nuevos
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # temporales fuera siempre
        log("Temporales borrados")


def reemplazar(clip_id: str, ollama=None, modelo="large-v3"):
    """Descarta un clip y saca otro del mismo directo, sin repetir tramos."""
    c = almacen.obtener(clip_id)
    almacen.actualizar(clip_id, estado="descartado")
    o = c["origen"]
    dur = round(c["fin"] - c["inicio"])
    # vuelve a analizar ±20 min alrededor, sin repetir ningún tramo ya usado
    desde = max(0, c["inicio"] - 1200)
    usados = [(x["inicio"], x["fin"]) for x in almacen.cargar()
              if x["origen"].get("url") == o.get("url")]
    log(f"Buscando reemplazo de {clip_id}…")
    return procesar(o["url"], clips=1, duracion=dur, desde=str(desde),
                    hasta=str(c["fin"] + 1200), campana=c.get("campana", ""),
                    modelo=modelo, ollama=ollama, excluir=usados)
