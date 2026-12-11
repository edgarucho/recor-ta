# RECOR-TA

Fábrica local de clips verticales a partir de directos (YouTube, Twitch, Kick) o de un
video en tu disco. Todo corre en tu PC: Whisper en la RTX 3080 y render con NVENC.

## Qué hace

1. Baja **solo el audio** del directo (o del tramo que elijas).
2. Transcribe con **Whisper large-v3** local (faster-whisper, GPU).
3. Busca los **picos**: subidas de volumen, gritos, risas, palabras de reacción y, si hay,
   ráfagas en el chat (repeticiones de YouTube).
4. Escoge momentos que **empiezan y terminan en frase completa**, para que se entiendan sin contexto.
5. Baja **solo los tramos de video** de esos momentos.
6. Arma el clip **9:16**: cámara del streamer arriba y juego abajo (o pantalla completa si
   no hay cámara), **gancho** en caja blanca con letras negras y **subtítulos** de 1 a 3
   palabras con la palabra activa en amarillo.
7. Renderiza con **NVENC** y borra los temporales.

## Instalar (Windows)

```powershell
git clone https://github.com/edgarucho/recor-ta.git
cd recor-ta
powershell -ExecutionPolicy Bypass -File instalar.ps1
```

Instala Python, FFmpeg (si faltan), las dependencias y el modelo de Whisper.

## Usar

```powershell
.\recorta.bat procesar "https://www.youtube.com/watch?v=..." --clips 3 --duracion 30
.\recorta.bat procesar "https://www.twitch.tv/videos/..." --desde 1:00:00 --hasta 2:30:00
.\recorta.bat procesar "D:\directos\stream.mp4" --duracion 45 --campana "Nombre campaña"
.\recorta.bat panel                      # abre http://127.0.0.1:8765
.\recorta.bat lista --estado revisar
.\recorta.bat gancho ID "NADIE ESPERABA ESTO"   # cambia el gancho y re-renderiza
.\recorta.bat estado ID aprobado|descartado|publicado
.\recorta.bat reemplazar ID              # descarta y saca otro momento del mismo directo
.\recorta.bat limpiar --publicados --descartados
```

Opciones de `procesar`: `--clips` (3), `--duracion` 8/15/20/30/45/60, `--desde`/`--hasta`
(tramo a analizar), `--campana`, `--idioma es`, `--ollama MODELO` (gancho con un LLM local
de Ollama), `--sin-gancho`, `--gancho-seg 4` (el gancho se ve solo los primeros segundos),
`--sin-chat`.

Los clips quedan en `%USERPROFILE%\RECOR-TA\clips\<id>\clip.mp4` (cambia la carpeta con la
variable `RECORTA_HOME`).

## Panel

Columnas **Por revisar / Aprobados / Descartados**, con reproductor, edición del gancho
(re-renderiza al guardar) y botones para mover clips. Solo escucha en `127.0.0.1`.
