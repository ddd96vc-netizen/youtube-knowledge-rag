"""
DDDreaM-RAG - Paso 2: Indexado (chunking + embeddings + ChromaDB)
--------------------------------------------------------------------
Lee todos los JSON generados por descargar_transcripciones.py (carpeta
'transcripciones/'), los trocea en fragmentos de texto manejables,
genera un embedding (vector) para cada fragmento con un modelo local
gratuito, y los guarda en una base de datos vectorial local (ChromaDB).

Instalación necesaria (una sola vez):
    pip install sentence-transformers chromadb --break-system-packages

Uso:
    python indexar_transcripciones.py

Puedes ejecutarlo varias veces según vayas añadiendo más JSON a
'transcripciones/' - solo indexa lo que aún no esté en la base de datos.
"""

import json
import os

import chromadb
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------------
# CONFIGURACIÓN
# ---------------------------------------------------------------------------
CARPETA_TRANSCRIPCIONES = "transcripciones"
CARPETA_BASE_DATOS = "chroma_db"          # aquí vivirá tu base vectorial local
NOMBRE_COLECCION = "profesor_trading"
ARCHIVO_AUTORES = "autores.json"          # generado por detectar_autores.py

# Tamaño del "trozo" de texto (en número de fragmentos de subtítulo que se
# juntan). Cada fragmento de subtítulo dura pocos segundos, así que agrupamos
# varios para tener trozos con contexto completo (~30-45 segundos de habla).
FRAGMENTOS_POR_CHUNK = 12
SOLAPAMIENTO = 3  # cuántos fragmentos se repiten entre un chunk y el siguiente

# Modelo de embeddings local y gratuito. Este es multiidioma (funciona bien
# con español e inglés mezclados) y es ligero, corre sin GPU sin problema.
MODELO_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"


def segundos_a_mmss(segundos: float) -> str:
    m = int(segundos // 60)
    s = int(segundos % 60)
    return f"{m}:{s:02d}"


def cargar_autores() -> dict:
    """Carga autores.json (video_id -> {nombre, canal_url}) si existe."""
    if os.path.exists(ARCHIVO_AUTORES):
        with open(ARCHIVO_AUTORES, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def trocear_transcripcion(datos_video: dict) -> list[dict]:
    """Agrupa los fragmentos de subtítulo en chunks más grandes con overlap."""
    fragmentos = datos_video["fragmentos"]
    chunks = []

    i = 0
    while i < len(fragmentos):
        grupo = fragmentos[i : i + FRAGMENTOS_POR_CHUNK]
        if not grupo:
            break

        texto_chunk = " ".join(f["texto"] for f in grupo).replace("\n", " ").strip()
        inicio = grupo[0]["inicio_segundos"]
        fin = grupo[-1]["inicio_segundos"] + grupo[-1]["duracion_segundos"]

        chunks.append({
            "texto": texto_chunk,
            "inicio_segundos": inicio,
            "fin_segundos": fin,
            "timestamp_legible": segundos_a_mmss(inicio),
        })

        i += FRAGMENTOS_POR_CHUNK - SOLAPAMIENTO  # avanzamos con solapamiento

    return chunks


def main():
    if not os.path.isdir(CARPETA_TRANSCRIPCIONES):
        print(f"⚠️  No existe la carpeta '{CARPETA_TRANSCRIPCIONES}'. "
              f"Ejecuta primero descargar_transcripciones.py")
        return

    archivos_json = [
        f for f in os.listdir(CARPETA_TRANSCRIPCIONES) if f.endswith(".json")
    ]
    if not archivos_json:
        print(f"⚠️  No hay archivos .json en '{CARPETA_TRANSCRIPCIONES}'.")
        return

    print(f"Cargando modelo de embeddings ({MODELO_EMBEDDINGS})... "
          f"(la primera vez tarda un poco, descarga el modelo)")
    modelo = SentenceTransformer(MODELO_EMBEDDINGS)

    cliente_chroma = chromadb.PersistentClient(path=CARPETA_BASE_DATOS)
    coleccion = cliente_chroma.get_or_create_collection(NOMBRE_COLECCION)

    autores = cargar_autores()
    if not autores:
        print("⚠️  No se encontró 'autores.json'. Los chunks nuevos se indexarán "
              "sin nombre de trader (puedes correr detectar_autores.py primero, "
              "o añadirlo después).")

    total_chunks_nuevos = 0

    for archivo in archivos_json:
        ruta = os.path.join(CARPETA_TRANSCRIPCIONES, archivo)
        with open(ruta, "r", encoding="utf-8") as f:
            datos_video = json.load(f)

        video_id = datos_video["video_id"]
        chunks = trocear_transcripcion(datos_video)

        datos_autor = autores.get(video_id, {})
        nombre_autor = datos_autor.get("nombre", "Desconocido")
        canal_url = datos_autor.get("canal_url", "")

        # Comprobamos qué chunks de ESTE vídeo ya existen - consulta pequeña
        # (nunca toda la base de datos, para no chocar con el límite de
        # SQLite en bibliotecas grandes: "too many SQL variables").
        chunk_ids_candidatos = [f"{video_id}_{idx}" for idx in range(len(chunks))]
        if coleccion.count() > 0 and chunk_ids_candidatos:
            existentes = coleccion.get(ids=chunk_ids_candidatos)
            ids_existentes_video = set(existentes["ids"])
        else:
            ids_existentes_video = set()

        textos_nuevos, ids_nuevos, metadatos_nuevos = [], [], []

        for idx, chunk in enumerate(chunks):
            chunk_id = chunk_ids_candidatos[idx]
            if chunk_id in ids_existentes_video:
                continue  # ya estaba indexado

            textos_nuevos.append(chunk["texto"])
            ids_nuevos.append(chunk_id)
            metadatos_nuevos.append({
                "video_id": video_id,
                "autor": nombre_autor,
                "canal_url": canal_url,
                "url": datos_video["url"],
                "idioma": datos_video["idioma"],
                "inicio_segundos": chunk["inicio_segundos"],
                "timestamp_legible": chunk["timestamp_legible"],
                "url_con_timestamp": f"{datos_video['url']}&t={int(chunk['inicio_segundos'])}s",
            })

        if not textos_nuevos:
            print(f"  {video_id}: ya estaba indexado, se salta")
            continue

        print(f"  {video_id}: generando embeddings para {len(textos_nuevos)} chunks nuevos...")
        vectores = modelo.encode(textos_nuevos, show_progress_bar=False).tolist()

        coleccion.add(
            ids=ids_nuevos,
            embeddings=vectores,
            documents=textos_nuevos,
            metadatas=metadatos_nuevos,
        )

        total_chunks_nuevos += len(textos_nuevos)

    print(f"\n✅ Indexado completo. {total_chunks_nuevos} chunks nuevos añadidos.")
    print(f"   Total en la base de datos: {coleccion.count()} chunks.")


if __name__ == "__main__":
    main()