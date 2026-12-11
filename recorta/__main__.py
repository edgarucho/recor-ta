"""Línea de comandos de RECOR-TA.

  python -m recorta procesar URL_O_ARCHIVO [--clips 3] [--duracion 30] [--desde 1:00:00] [--hasta 2:00:00]
  python -m recorta panel
  python -m recorta lista [--estado revisar]
  python -m recorta estado ID aprobado|descartado|revisar|publicado
  python -m recorta gancho ID "NUEVO GANCHO"
  python -m recorta reemplazar ID
  python -m recorta limpiar [--publicados] [--descartados] [--todo]
"""
import argparse
import json
import sys

from . import almacen, panel, proceso, render


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="recorta", description="RECOR-TA: clips verticales de directos")
    sp = ap.add_subparsers(dest="cmd", required=True)

    p = sp.add_parser("procesar", help="Sacar clips de un directo o archivo")
    p.add_argument("entrada")
    p.add_argument("--clips", type=int, default=3)
    p.add_argument("--duracion", type=int, default=30, choices=[8, 15, 20, 30, 45, 60])
    p.add_argument("--desde", help="Inicio del tramo a analizar (ej. 1:30:00)")
    p.add_argument("--hasta", help="Fin del tramo a analizar")
    p.add_argument("--campana", default="", help="Nombre de la campaña (etiqueta)")
    p.add_argument("--modelo", default="large-v3", help="Modelo de Whisper")
    p.add_argument("--idioma", default=None, help="es, en… (auto si se omite)")
    p.add_argument("--ollama", default=None, help="Modelo de Ollama para el gancho (opcional)")
    p.add_argument("--sin-gancho", action="store_true")
    p.add_argument("--gancho-seg", type=float, default=None, help="Segundos que se ve el gancho")
    p.add_argument("--sin-chat", action="store_true")

    q = sp.add_parser("panel", help="Abrir el panel en el navegador")
    q.add_argument("--puerto", type=int, default=8765)
    q.add_argument("--no-abrir", action="store_true")

    q = sp.add_parser("lista")
    q.add_argument("--estado", choices=almacen.ESTADOS)

    q = sp.add_parser("estado")
    q.add_argument("id")
    q.add_argument("estado", choices=almacen.ESTADOS)

    q = sp.add_parser("gancho")
    q.add_argument("id")
    q.add_argument("texto")

    q = sp.add_parser("reemplazar")
    q.add_argument("id")
    q.add_argument("--ollama", default=None)

    q = sp.add_parser("limpiar", help="Borrar clips publicados/descartados y temporales")
    q.add_argument("--publicados", action="store_true")
    q.add_argument("--descartados", action="store_true")
    q.add_argument("--todo", action="store_true")

    a = ap.parse_args(argv)
    if a.cmd == "procesar":
        ids = proceso.procesar(a.entrada, a.clips, a.duracion, a.desde, a.hasta, a.campana,
                               a.modelo, a.idioma, a.ollama, a.sin_gancho, a.gancho_seg,
                               not a.sin_chat)
        for i in ids:
            print(almacen.raiz() / "clips" / i / "clip.mp4")
    elif a.cmd == "panel":
        panel.servir(a.puerto, not a.no_abrir)
    elif a.cmd == "lista":
        for c in almacen.cargar():
            if a.estado and c["estado"] != a.estado:
                continue
            print(json.dumps({k: c.get(k) for k in ("id", "estado", "campana", "gancho",
                                                    "inicio", "fin", "puntaje")},
                             ensure_ascii=False))
    elif a.cmd == "estado":
        almacen.actualizar(a.id, estado=a.estado)
    elif a.cmd == "gancho":
        almacen.actualizar(a.id, gancho=a.texto)
        render.render(a.id)
    elif a.cmd == "reemplazar":
        for i in proceso.reemplazar(a.id, a.ollama) or []:
            print(almacen.raiz() / "clips" / i / "clip.mp4")
    elif a.cmd == "limpiar":
        import shutil
        n = 0
        for c in almacen.cargar():
            if a.todo or (a.publicados and c["estado"] == "publicado") or \
                    (a.descartados and c["estado"] == "descartado"):
                almacen.borrar(c["id"])
                n += 1
        shutil.rmtree(almacen.raiz() / "tmp", ignore_errors=True)
        print(f"Borrados {n} clips y los temporales")


if __name__ == "__main__":
    main()
