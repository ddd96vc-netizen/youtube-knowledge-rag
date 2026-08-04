"""
DDDreaM-RAG - Actualizar el AUTOR en los chunks que ya estaban indexados
--------------------------------------------------------------------------
Cuando indexaste tus 5.428 chunks, aun no existia autores.json, asi que
quedaron guardados sin el nombre del trader. Este script corrige eso SIN
recalcular embeddings (que seria lento e innecesario) - solo actualiza
la metadata (autor + canal_url) de cada chunk ya existente en ChromaDB.

Requiere que ya hayas corrido detectar_autores.py (autores.json debe existir).

Uso:
    py -3.12 actualizar_autores_chroma.py

Es seguro correrlo varias veces (por ejemplo despues de añadir mas vídeos
al autores.json) - simplemente vuelve a escribir la metadata actualizada.
"""

import json
import os

import chromadb

CARPETA_BASE_DATOS = "chroma_db"
NOMBRE_COLECCION = "profesor_trading"
ARCHIVO_AUTORES = "autores.json"

TAMANO_LOTE = 500  # cuantos chunks se actualizan de golpe por llamada


def main():
    if not os.path.exists(ARCHIVO_AUTORES):
        print(f"[!] No existe '{ARCHIVO_AUTORES}'. Corre primero detectar_autores.py")
        return

    with open(ARCHIVO_AUTORES, "r", encoding="utf-8") as f:
        autores = json.load(f)

    cliente_chroma = chromadb.PersistentClient(path=CARPETA_BASE_DATOS)
    coleccion = cliente_chroma.get_or_create_collection(NOMBRE_COLECCION)

    total = coleccion.count()
    if total == 0:
        print("[!] La base de datos esta vacia. Corre indexar_transcripciones.py primero.")
        return

    print(f"Actualizando autor en {total} chunks ya indexados...\n")

    # Leemos la base por PAGINAS en vez de pedirla entera de golpe - con
    # bibliotecas grandes, un get() sin paginar choca con el límite de
    # SQLite ("too many SQL variables").
    ids = []
    metadatas = []
    offset = 0
    while offset < total:
        pagina = coleccion.get(limit=TAMANO_LOTE, offset=offset)
        ids.extend(pagina["ids"])
        metadatas.extend(pagina["metadatas"])
        offset += TAMANO_LOTE

    actualizados = 0
    nuevas_metadatas = []

    for meta in metadatas:
        video_id = meta.get("video_id")
        datos_autor = autores.get(video_id, {})
        nombre_autor = datos_autor.get("nombre", "Desconocido")
        canal_url = datos_autor.get("canal_url", "")

        if meta.get("autor") != nombre_autor or meta.get("canal_url") != canal_url:
            actualizados += 1

        meta_nueva = dict(meta)
        meta_nueva["autor"] = nombre_autor
        meta_nueva["canal_url"] = canal_url
        nuevas_metadatas.append(meta_nueva)

    # ChromaDB permite actualizar en lotes - lo hacemos por si tienes muchos miles
    for i in range(0, len(ids), TAMANO_LOTE):
        lote_ids = ids[i:i + TAMANO_LOTE]
        lote_metas = nuevas_metadatas[i:i + TAMANO_LOTE]
        coleccion.update(ids=lote_ids, metadatas=lote_metas)
        print(f"  Actualizado lote {i + 1}-{i + len(lote_ids)} de {total}")

    print(f"\n✅ Listo. {actualizados} chunk(s) recibieron un autor nuevo o corregido.")
    print(f"   Total de chunks en la base: {total} (todos con metadata de autor al dia).")


if __name__ == "__main__":
    main()