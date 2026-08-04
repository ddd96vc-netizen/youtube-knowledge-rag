"""
DDDreaM-RAG - Script maestro: agregar videos nuevos de un tirón
--------------------------------------------------------------------------
Corre los 3 pasos seguidos, sin que tengas que ejecutar cada script uno
por uno:

    1. Descargar transcripciones de los videos nuevos
    2. Detectar el autor/canal de cada uno
    3. Indexarlos (con el autor ya incluido en la metadata)

Requiere que descargar_transcripciones.py, detectar_autores.py e
indexar_transcripciones.py esten en la MISMA carpeta que este archivo.

USO:
    1. Pega tus URLs nuevas en NUEVOS_VIDEOS mas abajo.
    2. Ejecuta: py -3.12 agregar_videos.py

Los tres scripts ya son "inteligentes" - saltan lo que ya esta hecho, asi
que no pasa nada si dejas videos viejos en la lista por error, ni si el
script se corta a mitad y lo vuelves a lanzar.
"""

# =============================================================================
# PEGA AQUI TUS URLS NUEVAS (puedes dejar tambien las viejas, se saltan solas)
# =============================================================================
NUEVOS_VIDEOS = [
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


def separador(titulo: str) -> None:
    print("\n" + "=" * 70)
    print(f"  {titulo}")
    print("=" * 70 + "\n")


def main():
    if not NUEVOS_VIDEOS or NUEVOS_VIDEOS == ["https://www.youtube.com/watch?v=EJEMPLO123"]:
        print("[!] No has puesto videos reales en NUEVOS_VIDEOS todavia.")
        print("    Edita este archivo y pega tus URLs antes de correrlo.")
        return

    # -------------------------------------------------------------------
    # PASO 1: Descargar transcripciones
    # -------------------------------------------------------------------
    separador("PASO 1/3 - Descargando transcripciones")
    import descargar_transcripciones as paso1
    paso1.VIDEOS = NUEVOS_VIDEOS
    paso1.main()

    # -------------------------------------------------------------------
    # PASO 2: Detectar autor de cada video
    # -------------------------------------------------------------------
    separador("PASO 2/3 - Detectando autor (canal) de cada video")
    import detectar_autores as paso2
    paso2.main()

    # -------------------------------------------------------------------
    # PASO 3: Indexar (embeddings + ChromaDB, con autor incluido)
    # -------------------------------------------------------------------
    separador("PASO 3/3 - Indexando en la base de datos")
    import indexar_transcripciones as paso3
    paso3.main()

    separador("LISTO - Pipeline completo")
    print("Tus videos nuevos ya estan descargados, etiquetados con su autor,")
    print("e indexados. Ya puedes preguntarle con preguntar.py o app.py")


if __name__ == "__main__":
    main()
