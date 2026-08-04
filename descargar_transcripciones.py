"""
DDDreaM-RAG - Paso 1 (v2): Descarga de transcripciones con pausas anti-bloqueo
-------------------------------------------------------------------------------
Igual que la versión anterior, pero añade:
  - Una PAUSA ALEATORIA entre cada descarga (para no saturar a YouTube).
  - Salta automáticamente los vídeos que YA tengas descargados (no repite trabajo).
  - Si YouTube empieza a bloquear, hace una ESPERA LARGA y reintenta ese vídeo
    una vez antes de rendirse, para darle tiempo a que se relaje el bloqueo.

Uso:
    1. Rellena la lista VIDEOS más abajo.
    2. Ejecuta: py -3.12 descargar_transcripciones.py

Puedes cortarlo (Ctrl+C) y volver a lanzarlo cuando quieras: como salta lo ya
descargado, retoma donde se quedo sin repetir.
"""

import json
import os
import random
import re
import time
from datetime import datetime

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable,
)

# ---------------------------------------------------------------------------
# 1. CONFIGURA AQUI TUS VIDEOS
# ---------------------------------------------------------------------------
 
VIDEOS = [
    "https://youtu.be/4FcASzQRp7w",
    "https://youtu.be/JioLEwf7UBQ",
    "https://youtu.be/AP2riNQzCRU",
    "https://youtu.be/j4grK7MId-8",
    "https://youtu.be/_gYwsVe3LSw",
    "https://youtu.be/txWaMpSzHhM",
    "https://youtu.be/4Pc_von1wS4",
    "https://youtu.be/7UZushUSpLQ?list=PL1xI23WKVWicMYEhxhgWxJ9wfGUR9iP9x",
    "https://youtu.be/jfe1Zl-5EQI?list=PL1xI23WKVWicMYEhxhgWxJ9wfGUR9iP9x",
    "https://youtu.be/JVQJ-nUGT0o?list=PL1xI23WKVWicMYEhxhgWxJ9wfGUR9iP9x",
    "https://youtu.be/7UZushUSpLQ",
    "https://youtu.be/yFoBnM0iSlc",
    "https://youtu.be/d0wt45LbvWo",
    "https://youtu.be/VNsh-8cS2Tg",
    "https://youtu.be/WFTiEq8YsCc",
    
]
 

CARPETA_SALIDA = "transcripciones"
IDIOMAS_PREFERIDOS = ["es", "en"]

# ---------------------------------------------------------------------------
# 2. AJUSTES ANTI-BLOQUEO (puedes tocarlos si quieres)
# ---------------------------------------------------------------------------
# Pausa aleatoria entre cada video: espera un numero de segundos entre estos
# dos valores. Aleatorio a proposito: un ritmo fijo parece mas "de robot".
PAUSA_MIN_SEGUNDOS = 2.0
PAUSA_MAX_SEGUNDOS = 5.0

# Si YouTube bloquea (IP ban), esperamos este tiempo largo antes de reintentar
# ese mismo video una vez. Si vuelve a fallar, lo damos por pendiente y seguimos.
ESPERA_TRAS_BLOQUEO_SEGUNDOS = 60
MAX_REINTENTOS_POR_BLOQUEO = 1


def extraer_video_id(url_o_id: str) -> str:
    patrones = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11}).*",
        r"^([0-9A-Za-z_-]{11})$",
    ]
    for patron in patrones:
        match = re.search(patron, url_o_id)
        if match:
            return match.group(1)
    raise ValueError(f"No he podido extraer el ID de: {url_o_id}")


def es_error_de_bloqueo(excepcion: Exception) -> bool:
    """Detecta si el error viene del bloqueo de IP de YouTube."""
    texto = str(excepcion).lower()
    return (
        "blocking requests" in texto
        or "ipblocked" in texto
        or "requestblocked" in texto
        or "too many requests" in texto
    )


def descargar_transcripcion(video_id: str) -> dict | None:
    """Descarga la transcripcion y la devuelve estructurada. Si detecta bloqueo
    de IP, deja que la excepcion suba para que intentar_descarga la maneje."""
    ytt_api = YouTubeTranscriptApi()
    lista_transcripciones = ytt_api.list(video_id)

    transcripcion = None
    idioma_usado = None

    for idioma in IDIOMAS_PREFERIDOS:
        try:
            transcripcion = lista_transcripciones.find_transcript([idioma])
            idioma_usado = idioma
            break
        except NoTranscriptFound:
            continue

    if transcripcion is None:
        transcripcion = next(iter(lista_transcripciones))
        idioma_usado = transcripcion.language_code

    fragmentos = transcripcion.fetch()

    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "idioma": idioma_usado,
        "fecha_descarga": datetime.now().isoformat(),
        "fragmentos": [
            {
                "texto": frag.text,
                "inicio_segundos": round(frag.start, 2),
                "duracion_segundos": round(frag.duration, 2),
            }
            for frag in fragmentos
        ],
    }


def intentar_descarga(video_id: str):
    """Envuelve la descarga con manejo de errores y reintento ante bloqueo.
    Devuelve (estado, datos) donde estado es: 'ok' o 'fallo'."""
    reintentos_bloqueo = 0

    while True:
        try:
            datos = descargar_transcripcion(video_id)
            return ("ok", datos)

        except TranscriptsDisabled:
            print(f"  [!] {video_id}: transcripciones desactivadas por el creador")
            return ("fallo", None)
        except NoTranscriptFound:
            print(f"  [!] {video_id}: no se encontro transcripcion en ningun idioma")
            return ("fallo", None)
        except VideoUnavailable:
            print(f"  [!] {video_id}: video no disponible (privado/borrado)")
            return ("fallo", None)
        except Exception as e:
            if es_error_de_bloqueo(e) and reintentos_bloqueo < MAX_REINTENTOS_POR_BLOQUEO:
                reintentos_bloqueo += 1
                print(f"  [...] {video_id}: YouTube esta bloqueando. Espero "
                      f"{ESPERA_TRAS_BLOQUEO_SEGUNDOS}s y reintento "
                      f"({reintentos_bloqueo}/{MAX_REINTENTOS_POR_BLOQUEO})...")
                time.sleep(ESPERA_TRAS_BLOQUEO_SEGUNDOS)
                continue
            elif es_error_de_bloqueo(e):
                print(f"  [!] {video_id}: sigue bloqueado tras reintentar. "
                      f"Lo dejo pendiente para mas tarde.")
                return ("fallo", None)
            else:
                print(f"  [!] {video_id}: error inesperado -> {e}")
                return ("fallo", None)


def main():
    os.makedirs(CARPETA_SALIDA, exist_ok=True)

    print(f"Procesando {len(VIDEOS)} video(s)...\n")

    exitos, fallos, saltados = 0, 0, 0
    total = len(VIDEOS)

    for i, entrada in enumerate(VIDEOS, 1):
        try:
            video_id = extraer_video_id(entrada)
        except ValueError as e:
            print(f"  [!] {e}")
            fallos += 1
            continue

        ruta_salida = os.path.join(CARPETA_SALIDA, f"{video_id}.json")
        if os.path.exists(ruta_salida):
            print(f"[{i}/{total}] {video_id}: ya descargado, se salta")
            saltados += 1
            continue

        print(f"[{i}/{total}] -> Descargando {video_id}...")
        estado, datos = intentar_descarga(video_id)

        if estado == "ok" and datos:
            with open(ruta_salida, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=2)
            n_fragmentos = len(datos["fragmentos"])
            print(f"  [OK] Guardado ({datos['idioma']}, {n_fragmentos} fragmentos)")
            exitos += 1
        else:
            fallos += 1

        if i < total:
            pausa = random.uniform(PAUSA_MIN_SEGUNDOS, PAUSA_MAX_SEGUNDOS)
            time.sleep(pausa)

    print(f"\nResumen: {exitos} descargados, {saltados} ya existian, {fallos} fallidos.")
    if fallos > 0:
        print("Nota: si los fallos son por bloqueo de IP, espera unas horas y "
              "vuelve a lanzar el script - retomara solo los que falten.")


if __name__ == "__main__":
    main()