"""Gancho del clip: con un LLM local (Ollama) si está disponible; si no, heurístico."""
import json
import urllib.request

from .picos import gancho_heuristico
from .util import log

PROMPT = """Eres editor de clips virales de streamers en español.
Escribe UN gancho corto (máximo 8 palabras, sin comillas, sin hashtags, sin emojis)
para la parte de arriba de un clip vertical. Debe dar curiosidad y entenderse sin contexto.
No inventes hechos que no estén en la transcripción.

Transcripción del clip:
{texto}

Gancho:"""


def generar(texto: str, modelo_ollama=None) -> str:
    if modelo_ollama:
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:11434/api/generate",
                data=json.dumps({"model": modelo_ollama, "prompt": PROMPT.format(texto=texto[:2500]),
                                 "stream": False, "options": {"temperature": 0.6}}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                g = json.loads(r.read())["response"].strip().splitlines()[0]
            g = g.strip(' "“”*#').upper()
            if 2 <= len(g.split()) <= 12:
                return g
        except Exception as e:
            log(f"Ollama no respondió ({e}); uso gancho heurístico")
    return gancho_heuristico(texto)
