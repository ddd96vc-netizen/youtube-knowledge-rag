"""
DDDreaM-RAG - Paso extra: Detectar el AUTOR (trader) de cada video
--------------------------------------------------------------------
Lee los video_id que ya tienes en la carpeta 'transcripciones/' y, usando
yt-dlp, averigua a que CANAL de YouTube pertenece cada uno: el NOMBRE del
canal y el LINK directo al canal (por si quieres ir a verlo tu mismo).

Genera 'autores.json' con el mapa:
    video_id -> {"nombre": "Nombre del Canal", "canal_url": "https://..."}

Instalacion necesaria (una sola vez):
    py -3.12 -m pip install yt-dlp

Uso:
    py -3.12 detectar_autores.py

Igual que con las transcripciones, YouTube puede bloquear si vas muy rapido.
El script ya mete pausas entre video y video. Si te bloquea, cambia de red
(datos moviles) y relanzalo: retoma solo los que falten.
"""

import json
import os
import random
import time

import yt_dlp

CARPETA_TRANSCRIPCIONES = "transcripciones"
ARCHIVO_AUTORES = "autores.json"

PAUSA_MIN_SEGUNDOS = 2.0
PAUSA_MAX_SEGUNDOS = 5.0


def obtener_canal(video_id: str) -> dict | None:
    """Devuelve {'nombre': ..., 'canal_url': ...} de un video, sin descargarlo."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    opciones = {
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
    }
    try:
        with yt_dlp.YoutubeDL(opciones) as ydl:
            info = ydl.extract_info(url, download=False)

        nombre = info.get("channel") or info.get("uploader") or "DESCONOCIDO"
        # channel_url suele venir bien formado; uploader_url es el respaldo
        canal_url = info.get("channel_url") or info.get("uploader_url") or ""

        return {"nombre": nombre, "canal_url": canal_url}
    except Exception as e:
        print(f"  [!] {video_id}: no se pudo obtener el canal -> {e}")
        return None


def cargar_autores_existentes() -> dict:
    """Carga autores.json si existe. Migra automaticamente el formato viejo
    (video_id -> 'nombre suelto') al nuevo (video_id -> dict) si hace falta."""
    if not os.path.exists(ARCHIVO_AUTORES):
        return {}

    with open(ARCHIVO_AUTORES, "r", encoding="utf-8") as f:
        datos = json.load(f)

    migrado = False
    for video_id, valor in datos.items():
        if isinstance(valor, str):
            datos[video_id] = {"nombre": valor, "canal_url": ""}
            migrado = True

    if migrado:
        with open(ARCHIVO_AUTORES, "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=2)
        print("(Se migro autores.json al nuevo formato con canal_url)\n")

    return datos


def main():
    if not os.path.isdir(CARPETA_TRANSCRIPCIONES):
        print(f"[!] No existe la carpeta '{CARPETA_TRANSCRIPCIONES}'.")
        return

    ids = [
        f[:-5] for f in os.listdir(CARPETA_TRANSCRIPCIONES) if f.endswith(".json")
    ]
    if not ids:
        print("[!] No hay transcripciones en la carpeta.")
        return

    autores = cargar_autores_existentes()

    total = len(ids)
    print(f"Detectando el canal de {total} video(s)...\n")

    for i, video_id in enumerate(ids, 1):
        ya_completo = video_id in autores and autores[video_id].get("canal_url")
        if ya_completo:
            print(f"[{i}/{total}] {video_id}: ya detectado ({autores[video_id]['nombre']})")
            continue

        print(f"[{i}/{total}] -> Consultando {video_id}...")
        datos_canal = obtener_canal(video_id)

        if datos_canal:
            autores[video_id] = datos_canal
            print(f"  [OK] {video_id} -> {datos_canal['nombre']} ({datos_canal['canal_url']})")
            with open(ARCHIVO_AUTORES, "w", encoding="utf-8") as f:
                json.dump(autores, f, ensure_ascii=False, indent=2)

        if i < total:
            time.sleep(random.uniform(PAUSA_MIN_SEGUNDOS, PAUSA_MAX_SEGUNDOS))

    nombres_unicos = sorted(set(v["nombre"] for v in autores.values()))
    print(f"\n{'='*60}")
    print(f"Detectados {len(nombres_unicos)} traders/canales distintos:\n")
    for nombre in nombres_unicos:
        entradas_de_este = [v for v in autores.values() if v["nombre"] == nombre]
        n = len(entradas_de_este)
        link = entradas_de_este[0]["canal_url"] or "(sin link)"
        print(f"  - {nombre}: {n} video(s) -> {link}")
    print(f"{'='*60}")
    print(f"\nGuardado en '{ARCHIVO_AUTORES}'. "
          f"{len(autores)}/{total} videos etiquetados.")


if __name__ == "__main__":
    main()