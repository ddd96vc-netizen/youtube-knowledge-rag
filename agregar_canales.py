"""
DDDreaM-RAG - Cargar varios canales, de forma ciclica y sin intervencion
--------------------------------------------------------------------------
Le das una lista de canales. El script:
    1. Consulta TODOS los videos de esos canales (rapido, solo metadata)
    2. Los descarga uno por uno
    3. Si YouTube te bloquea la IP -> SE DETIENE AHI MISMO, sin mas intentos
    4. Cualquier OTRO tipo de fallo (video no disponible, sin transcripcion,
       etc.) NUNCA detiene el programa - se salta y sigue con el siguiente

Flujo pensado para que intervengas lo minimo:
    - Corres el script.
    - Descarga hasta que lo bloqueen.
    - Cambias de red (datos moviles / reinicias router).
    - Vuelves a correr EXACTAMENTE el mismo comando.
    - Reconoce al instante lo que ya bajaste (mirando si el archivo ya
      existe, no vuelve a intentar nada de eso) y sigue con lo que falta.
    - Repites hasta que ya no queda nada pendiente.

Si algun dia añades un canal o video nuevo a la lista CANALES, en la
siguiente corrida lo detecta y lo procesa igual, sin tocar nada mas.

Uso:
    py -3.12 agregar_canales.py
"""

import json
import os
import random
import time

import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable,
)

# =============================================================================
# PON AQUI TODOS LOS CANALES (uno o varios)
# =============================================================================
CANALES = [
    "https://www.youtube.com/@TimothySykesTrader"
    
]

CARPETA_SALIDA = "transcripciones"
ARCHIVO_DESCARTADOS = "videos_descartados.txt"  # fallos permanentes, para no reintentarlos cada vez

IDIOMAS_PREFERIDOS = ["es", "en"]
PAUSA_MIN_SEGUNDOS = 2.0
PAUSA_MAX_SEGUNDOS = 5.0


# -----------------------------------------------------------------------
# Obtener todos los videos de los canales (rapido, no descarga nada)
# -----------------------------------------------------------------------
def obtener_urls_canal(url_canal: str) -> list[str]:
    url_limpia = url_canal.rstrip("/")
    if not url_limpia.endswith("/videos"):
        url_limpia += "/videos"

    opciones = {"extract_flat": "in_playlist", "quiet": True, "no_warnings": True, "skip_download": True}
    with yt_dlp.YoutubeDL(opciones) as ydl:
        info = ydl.extract_info(url_limpia, download=False)

    entradas = info.get("entries", []) or []
    return [f"https://www.youtube.com/watch?v={e['id']}" for e in entradas if e.get("id")]


def extraer_video_id(url: str) -> str:
    return url.rstrip("/").split("v=")[-1].split("&")[0]


def es_error_de_bloqueo(excepcion: Exception) -> bool:
    texto = str(excepcion).lower()
    return (
        "blocking requests" in texto
        or "ipblocked" in texto
        or "requestblocked" in texto
        or "too many requests" in texto
    )


def cargar_descartados() -> set:
    if not os.path.exists(ARCHIVO_DESCARTADOS):
        return set()
    with open(ARCHIVO_DESCARTADOS, "r", encoding="utf-8") as f:
        return {linea.split("\t")[0].strip() for linea in f if linea.strip()}


def registrar_descartado(video_id: str, motivo: str) -> None:
    with open(ARCHIVO_DESCARTADOS, "a", encoding="utf-8") as f:
        f.write(f"{video_id}\t{motivo}\n")


# -----------------------------------------------------------------------
# Descargar UN video (misma logica que descargar_transcripciones.py)
# -----------------------------------------------------------------------
def descargar_transcripcion(video_id: str) -> dict:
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
        "fragmentos": [
            {"texto": f.text, "inicio_segundos": round(f.start, 2), "duracion_segundos": round(f.duration, 2)}
            for f in fragmentos
        ],
    }


def main():
    if any("EJEMPLO" in c for c in CANALES):
        print("[!] Pon canales reales en la lista CANALES antes de correr esto.")
        return

    os.makedirs(CARPETA_SALIDA, exist_ok=True)

    print(f"Consultando {len(CANALES)} canal(es)...")
    todas_las_urls = []
    for canal in CANALES:
        try:
            urls = obtener_urls_canal(canal)
            print(f"  {canal} -> {len(urls)} video(s)")
            todas_las_urls.extend(urls)
        except Exception as e:
            print(f"  [!] No se pudo consultar {canal}: {e}")

    # Quitar duplicados
    ids_vistos = set()
    urls_unicas = []
    for url in todas_las_urls:
        vid = extraer_video_id(url)
        if vid not in ids_vistos:
            ids_vistos.add(vid)
            urls_unicas.append(url)

    descartados_previos = cargar_descartados()
    total = len(urls_unicas)
    print(f"\nTotal de videos unicos entre todos los canales: {total}\n")

    nuevos_ok = 0
    ya_estaban = 0
    descartados_ahora = 0

    for i, url in enumerate(urls_unicas, 1):
        video_id = extraer_video_id(url)

        # Reconocimiento rapido de lo ya hecho - no vuelve a tocar YouTube para esto
        ruta_salida = os.path.join(CARPETA_SALIDA, f"{video_id}.json")
        if os.path.exists(ruta_salida):
            ya_estaban += 1
            continue

        if video_id in descartados_previos:
            continue  # ya sabiamos que este falla permanentemente, ni lo intentamos

        print(f"[{i}/{total}] -> Descargando {video_id}...")

        try:
            datos = descargar_transcripcion(video_id)
            with open(ruta_salida, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=2)
            print(f"  [OK] Guardado ({datos['idioma']}, {len(datos['fragmentos'])} fragmentos)")
            nuevos_ok += 1

        except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable) as e:
            print(f"  [!] {video_id}: fallo permanente ({type(e).__name__}), se descarta")
            registrar_descartado(video_id, type(e).__name__)
            descartados_ahora += 1

        except Exception as e:
            if es_error_de_bloqueo(e):
                print(f"\n{'='*60}")
                print("  YOUTUBE TE ESTA BLOQUEANDO - me detengo aqui")
                print(f"{'='*60}")
                print(f"Ya descargados en esta corrida: {nuevos_ok}")
                print(f"Cambia de red (datos moviles / reinicia router) y vuelve a")
                print(f"correr exactamente: py -3.12 agregar_canales.py")
                print(f"Reconocera solo lo que falta al instante.")
                return
            else:
                print(f"  [!] {video_id}: error no reconocido ({e}), se descarta por seguridad")
                registrar_descartado(video_id, str(e))
                descartados_ahora += 1

        time.sleep(random.uniform(PAUSA_MIN_SEGUNDOS, PAUSA_MAX_SEGUNDOS))

    # Si llegamos aqui, se completo TODO sin bloqueo
    print(f"\n{'='*60}")
    print("COMPLETO - todos los canales procesados sin bloqueo")
    print(f"{'='*60}")
    print(f"Nuevos descargados: {nuevos_ok} | Ya existian: {ya_estaban} | Descartados: {descartados_ahora}")

    print("\nContinuando automaticamente con autor + indexado...\n")
    import detectar_autores as paso2
    paso2.main()

    import indexar_transcripciones as paso3
    paso3.main()

    print("\nTODO EL PIPELINE TERMINADO. Ya puedes preguntarle con preguntar.py")


if __name__ == "__main__":
    main()
