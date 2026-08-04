"""
DDDreaM-RAG - Módulo de historial (memoria persistente de preguntas/respuestas)
--------------------------------------------------------------------------------
Este archivo no se ejecuta solo - lo usan preguntar.py y app.py para guardar
cada pregunta que le haces al profesor en un archivo local, para que puedas
repasarlas después sin gastar otra consulta a la API.

Guarda en 'historial_preguntas.json' (se crea solo la primera vez).

Si ya existe 'autores.json' (generado por detectar_autores.py), cada fuente
se etiqueta automáticamente con el nombre del trader. Si aún no lo tienes,
se guarda igual y el autor queda como null - no hace falta rehacer nada
después, el dato ya vive en el JSON, solo faltaría rellenarlo si algún día
quieres migrar el historial viejo (ver migrar_autores_en_historial() abajo).
"""

import json
import os

ARCHIVO_HISTORIAL = "historial_preguntas.json"
ARCHIVO_AUTORES = "autores.json"


def _cargar_autores() -> dict:
    """Carga el mapa video_id -> nombre del trader, si ya existe."""
    if os.path.exists(ARCHIVO_AUTORES):
        with open(ARCHIVO_AUTORES, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _cargar_historial() -> list:
    if os.path.exists(ARCHIVO_HISTORIAL):
        with open(ARCHIVO_HISTORIAL, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def guardar_en_historial(pregunta: str, respuesta: str, contexto: list[dict]) -> None:
    """Añade una entrada nueva al historial. 'contexto' es la lista de
    fragmentos usados (con su 'metadata'), tal como la devuelve buscar_contexto()."""
    autores = _cargar_autores()

    fuentes = []
    for item in contexto:
        meta = item["metadata"]
        video_id = meta["video_id"]
        datos_autor = autores.get(video_id)  # {"nombre":..., "canal_url":...} o None

        fuentes.append({
            "video_id": video_id,
            "autor": datos_autor["nombre"] if datos_autor else None,
            "canal_url": datos_autor["canal_url"] if datos_autor else None,
            "timestamp": meta["timestamp_legible"],
            "url": meta["url_con_timestamp"],
        })

    historial = _cargar_historial()
    historial.append({
        "pregunta": pregunta,
        "respuesta": respuesta,
        "fuentes": fuentes,
    })

    with open(ARCHIVO_HISTORIAL, "w", encoding="utf-8") as f:
        json.dump(historial, f, ensure_ascii=False, indent=2)


def migrar_autores_en_historial() -> int:
    """Opcional: si generaste autores.json DESPUÉS de tener ya preguntas
    guardadas, corre esto para rellenar los autores que faltaban en el
    historial viejo. Devuelve cuántas fuentes se actualizaron."""
    autores = _cargar_autores()
    historial = _cargar_historial()

    actualizados = 0
    for entrada in historial:
        for fuente in entrada["fuentes"]:
            if fuente.get("autor") is None and fuente["video_id"] in autores:
                datos_autor = autores[fuente["video_id"]]
                fuente["autor"] = datos_autor["nombre"]
                fuente["canal_url"] = datos_autor["canal_url"]
                actualizados += 1

    if actualizados:
        with open(ARCHIVO_HISTORIAL, "w", encoding="utf-8") as f:
            json.dump(historial, f, ensure_ascii=False, indent=2)

    return actualizados


if __name__ == "__main__":
    # Si corres este archivo directamente, hace la migración de autores
    n = migrar_autores_en_historial()
    print(f"{n} fuente(s) actualizadas con el nombre del autor en el historial.")