"""Panel local (solo 127.0.0.1): Por revisar / Aprobados / Descartados."""
import json
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import almacen, render

TRABAJOS = {}  # id -> {estado, entrada, clips, error, inicio}
_tlock = threading.Lock()


def _lanzar(datos: dict) -> str:
    import time
    from . import proceso
    tid = time.strftime("%H%M%S")
    with _tlock:
        TRABAJOS[tid] = {"estado": "procesando", "entrada": datos["entrada"], "clips": [],
                         "error": "", "inicio": time.strftime("%Y-%m-%d %H:%M")}

    def correr():
        try:
            ids = proceso.procesar(
                datos["entrada"], int(datos.get("clips", 3)), int(datos.get("duracion", 30)),
                datos.get("desde") or None, datos.get("hasta") or None,
                datos.get("campana", ""), idioma=datos.get("idioma") or None,
                ollama=datos.get("ollama") or None)
            TRABAJOS[tid].update(estado="listo", clips=ids)
        except Exception as e:
            TRABAJOS[tid].update(estado="error", error=str(e)[-500:])

    threading.Thread(target=correr, daemon=True).start()
    return tid

HTML = r"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RECOR-TA</title><style>
:root{--ink:#241d16;--paper:#f6efe5;--acc:#c5572a;--line:#e3d8c8}
*{box-sizing:border-box}body{margin:0;font:15px/1.4 system-ui,Segoe UI,sans-serif;background:var(--paper);color:var(--ink)}
header{display:flex;align-items:baseline;gap:16px;padding:18px 24px;border-bottom:1px solid var(--line)}
h1{margin:0;font-size:22px;letter-spacing:.04em}h1 b{color:var(--acc)}
main{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;padding:18px 24px}
section h2{font-size:14px;text-transform:uppercase;letter-spacing:.08em;margin:0 0 10px}
.n{color:var(--acc)}.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px;margin-bottom:14px}
video{width:100%;aspect-ratio:9/16;background:#000;border-radius:6px}
.meta{font-size:12px;opacity:.75;margin:6px 0}.txt{font-size:12px;max-height:60px;overflow:auto;opacity:.8}
input{width:100%;padding:7px;border:1px solid var(--line);border-radius:6px;font:inherit;margin:6px 0}
.b{display:flex;gap:6px;flex-wrap:wrap}button{border:0;border-radius:6px;padding:7px 10px;font:inherit;cursor:pointer;background:var(--line);color:var(--ink)}
button.ok{background:var(--ink);color:var(--paper)}button.no{background:#f1d9cf}
button:focus-visible,input:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
@media(max-width:900px){main{grid-template-columns:1fr}}
</style></head><body><header><h1>RECOR<b>-</b>TA</h1><span id="s"></span></header>
<form id="f" style="display:flex;gap:8px;flex-wrap:wrap;padding:12px 24px;border-bottom:1px solid var(--line)">
<input name="entrada" placeholder="Link del directo o ruta del video" style="flex:3;min-width:260px" aria-label="Entrada">
<input name="campana" placeholder="Campaña" style="flex:1;min-width:120px" aria-label="Campaña">
<input name="clips" type="number" value="3" min="1" max="10" style="width:70px" aria-label="Clips">
<select name="duracion" aria-label="Duración"><option>8</option><option>15</option><option>20</option><option selected>30</option><option>45</option><option>60</option></select>
<input name="desde" placeholder="Desde 0:00:00" style="width:120px" aria-label="Desde">
<input name="hasta" placeholder="Hasta" style="width:100px" aria-label="Hasta">
<button class="ok" id="go">Procesar</button></form>
<div id="trab" style="padding:6px 24px;font-size:13px"></div>
<main><section><h2>Por revisar <span class="n" id="n-revisar"></span></h2><div id="revisar"></div></section>
<section><h2>Aprobados <span class="n" id="n-aprobado"></span></h2><div id="aprobado"></div></section>
<section><h2>Descartados <span class="n" id="n-descartado"></span></h2><div id="descartado"></div></section></main>
<script>
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
async function post(u,d){const r=await fetch(u,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d)});if(!r.ok)alert(await r.text());}
async function carga(){
 const cs=await (await fetch("/api/clips")).json();
 for(const k of ["revisar","aprobado","descartado"]){
  const l=cs.filter(c=>c.estado===k||(k==="aprobado"&&c.estado==="publicado"));
  document.getElementById("n-"+k).textContent=l.length;
  document.getElementById(k).innerHTML=l.map(c=>`<div class="card">
   <video controls preload="metadata" src="/media/${c.id}?v=${c.v||0}"></video>
   <div class="meta">${esc(c.id)} · ${esc(c.campana||"sin campaña")} · ${Math.round(c.fin-c.inicio)} s · puntaje ${c.puntaje}${c.estado==="publicado"?" · PUBLICADO":""}</div>
   <div class="meta">${esc(c.origen?.titulo)}</div>
   <input value="${esc(c.gancho)}" id="g-${c.id}" aria-label="Gancho">
   <div class="b"><button onclick="gancho('${c.id}')">Guardar gancho</button>
   ${k!=="aprobado"?`<button class="ok" onclick="est('${c.id}','aprobado')">Aprobar</button>`:""}
   ${k!=="descartado"?`<button class="no" onclick="est('${c.id}','descartado')">Descartar</button>`:""}
   ${k!=="revisar"?`<button onclick="est('${c.id}','revisar')">A revisar</button>`:""}</div>
   <div class="txt">${esc(c.texto)}</div></div>`).join("")||"<p class=meta>Vacío</p>";
 }}
async function est(id,e){await post(`/api/clips/${id}/estado`,{estado:e});carga();}
async function gancho(id){document.getElementById("s").textContent="Renderizando…";
 await post(`/api/clips/${id}/gancho`,{gancho:document.getElementById("g-"+id).value});
 document.getElementById("s").textContent="";carga();}
document.getElementById("f").onsubmit=async ev=>{ev.preventDefault();
 const d=Object.fromEntries(new FormData(ev.target));await post("/api/procesar",d);ev.target.entrada.value="";trab();};
async function trab(){const t=await (await fetch("/api/trabajos")).json();
 document.getElementById("trab").innerHTML=Object.entries(t).reverse().map(([k,v])=>
 `<div>Trabajo ${esc(k)}: <b>${esc(v.estado)}</b> · ${esc(v.entrada)} ${v.error?"· "+esc(v.error):""} ${v.clips.length?"· "+v.clips.length+" clips":""}</div>`).join("");
 if(Object.values(t).some(v=>v.estado==="procesando"))setTimeout(()=>{trab();carga();},5000);}
carga();trab();
</script></body></html>"""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, data, code=200):
        b = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/":
            b = HTML.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
        elif self.path == "/api/trabajos":
            self._json(TRABAJOS)
        elif self.path == "/api/clips":
            out = []
            for c in almacen.cargar():
                c = {k: v for k, v in c.items() if k != "palabras"}
                f = almacen.raiz() / "clips" / c["id"] / "clip.mp4"
                c["v"] = int(f.stat().st_mtime) if f.exists() else 0
                out.append(c)
            self._json(out)
        elif self.path.startswith("/media/"):
            cid = self.path.split("/")[2].split("?")[0]
            if not re.fullmatch(r"[\w-]+", cid):
                return self._json({"error": "id"}, 400)
            self._video(almacen.raiz() / "clips" / cid / "clip.mp4")
        else:
            self._json({"error": "no existe"}, 404)

    def _video(self, f):
        if not f.exists():
            return self._json({"error": "sin video"}, 404)
        tam = f.stat().st_size
        a, b = 0, tam - 1
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                a = int(m.group(1) or 0)
                b = int(m.group(2)) if m.group(2) else tam - 1
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {a}-{b}/{tam}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        with open(f, "rb") as fh:
            fh.seek(a)
            restante = b - a + 1
            try:
                while restante > 0:
                    trozo = fh.read(min(1 << 20, restante))
                    if not trozo:
                        break
                    self.wfile.write(trozo)
                    restante -= len(trozo)
            except (ConnectionResetError, BrokenPipeError):
                pass

    def do_POST(self):
        if self.path in ("/api/procesar", "/api/limpiar", "/api/reemplazar"):
            datos = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/api/procesar":
                if not str(datos.get("entrada", "")).strip():
                    return self._json({"error": "falta entrada"}, 400)
                return self._json({"trabajo": _lanzar(datos)})
            if self.path == "/api/reemplazar":
                from . import proceso
                cid = datos.get("id", "")
                tid = cid + "-r"
                TRABAJOS[tid] = {"estado": "procesando", "entrada": cid, "clips": [], "error": ""}

                def correr():
                    try:
                        TRABAJOS[tid].update(estado="listo", clips=proceso.reemplazar(cid) or [])
                    except Exception as e:
                        TRABAJOS[tid].update(estado="error", error=str(e)[-500:])
                threading.Thread(target=correr, daemon=True).start()
                return self._json({"trabajo": tid})
            import shutil
            n = 0
            for c in almacen.cargar():
                if c["estado"] in datos.get("estados", ["publicado", "descartado"]):
                    almacen.borrar(c["id"])
                    n += 1
            shutil.rmtree(almacen.raiz() / "tmp", ignore_errors=True)
            return self._json({"borrados": n})
        m = re.fullmatch(r"/api/clips/([\w-]+)/(estado|gancho)", self.path)
        if not m:
            return self._json({"error": "no existe"}, 404)
        cid, accion = m.groups()
        datos = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if accion == "estado":
                if datos.get("estado") not in almacen.ESTADOS:
                    return self._json({"error": "estado inválido"}, 400)
                almacen.actualizar(cid, estado=datos["estado"])
            else:
                almacen.actualizar(cid, gancho=str(datos.get("gancho", ""))[:120])
                render.render(cid)
            self._json({"ok": True})
        except Exception as e:
            self._json({"error": str(e)}, 500)


def servir(puerto: int = 8765, abrir: bool = True):
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), H)
    url = f"http://127.0.0.1:{puerto}"
    print(f"Panel RECOR-TA en {url}  (Ctrl+C para cerrar)")
    if abrir:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
