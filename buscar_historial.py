"""
DDDreaM-RAG - Buscar en tu historial de preguntas ya hechas
--------------------------------------------------------------------------
Busca por palabra clave dentro de las preguntas y respuestas que ya le
hiciste al profesor (guardadas en historial_preguntas.json). No gasta
nada de la API - es una búsqueda de texto simple sobre lo que ya tienes.

Uso:
    py -3.12 buscar_historial.py "sobreextension"
    py -3.12 buscar_historial.py "vwap"

Sin argumentos, lista TODAS las preguntas guardadas (solo el título, no
la respuesta completa), para que veas de un vistazo qué tienes ya.
"""

import json
import os
import sys
import textwrap

ARCHIVO_HISTORIAL = "historial_preguntas.json"


def cargar_historial() -> list:
    if not os.path.exists(ARCHIVO_HISTORIAL):
        print(f"[!] Aún no existe '{ARCHIVO_HISTORIAL}'. "
              f"Hazle alguna pregunta al profesor primero con preguntar.py")
        return []
    with open(ARCHIVO_HISTORIAL, "r", encoding="utf-8") as f:
        return json.load(f)


def listar_todas(historial: list) -> None:
    if not historial:
        print("El historial está vacío.")
        return

    print(f"Tienes {len(historial)} pregunta(s) guardada(s):\n")
    for i, entrada in enumerate(historial, 1):
        print(f"[{i}] {entrada['pregunta']}")
    print(f"\nPara ver una respuesta completa: "
          f"py -3.12 buscar_historial.py --ver {len(historial)}")
    print(f"Para buscar por palabra clave: "
          f"py -3.12 buscar_historial.py \"palabra\"")


def ver_entrada_completa(historial: list, numero: int) -> None:
    if numero < 1 or numero > len(historial):
        print(f"[!] No existe la pregunta #{numero}. Tienes {len(historial)} guardadas.")
        return

    entrada = historial[numero - 1]
    print("=" * 70)
    print(f"PREGUNTA: {entrada['pregunta']}")
    print("=" * 70)
    print(entrada["respuesta"])
    print("=" * 70)
    print("\nFuentes:")
    for f in entrada["fuentes"]:
        autor = f.get("autor") or "(autor aún no detectado)"
        linea = f"  - {autor} · {f['video_id']} @ {f['timestamp']} -> {f['url']}"
        if f.get("canal_url"):
            linea += f"  [canal: {f['canal_url']}]"
        print(linea)


def buscar_por_palabra(historial: list, palabra: str) -> None:
    palabra_lower = palabra.lower()
    coincidencias = []

    for i, entrada in enumerate(historial, 1):
        if palabra_lower in entrada["pregunta"].lower() or palabra_lower in entrada["respuesta"].lower():
            coincidencias.append((i, entrada))

    if not coincidencias:
        print(f"No hay ninguna pregunta guardada relacionada con '{palabra}'.")
        print("Prueba con otra palabra, o pregúntaselo directamente con preguntar.py")
        return

    print(f"Encontradas {len(coincidencias)} coincidencia(s) para '{palabra}':\n")
    for i, entrada in coincidencias:
        resumen = textwrap.shorten(entrada["respuesta"], width=180, placeholder="...")
        print(f"[{i}] {entrada['pregunta']}")
        print(f"    {resumen}\n")

    print(f"Para ver una respuesta completa: py -3.12 buscar_historial.py --ver <numero>")


def main():
    historial = cargar_historial()

    if len(sys.argv) < 2:
        listar_todas(historial)
        return

    if sys.argv[1] == "--ver":
        if len(sys.argv) < 3:
            print("Uso: py -3.12 buscar_historial.py --ver <numero>")
            return
        ver_entrada_completa(historial, int(sys.argv[2]))
        return

    palabra = " ".join(sys.argv[1:])
    buscar_por_palabra(historial, palabra)


if __name__ == "__main__":
    main()