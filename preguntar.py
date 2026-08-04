"""
DDDreaM-RAG - Paso 3: Preguntar al "profesor" (retrieval + generación)
--------------------------------------------------------------------------
Le haces una pregunta, busca los trozos de transcripción más relevantes de
todos los vídeos indexados, y se los manda a Claude para que dé una
respuesta razonada citando de qué vídeo/momento viene cada idea.

La configuración, el prompt de sistema y las funciones de búsqueda viven
en rag_core.py (compartido con app.py y preguntar_lote.py).

Instalación necesaria (una sola vez):
    pip install anthropic --break-system-packages

IMPORTANTE - necesitas una API key de Anthropic (esto es lo que se paga
por uso, distinto de una suscripción a claude.ai):
    1. Crea una cuenta en https://console.anthropic.com
    2. Genera una API key
    3. Configúrala como variable de entorno (nunca la escribas en el código):
       - Windows (PowerShell):  $env:ANTHROPIC_API_KEY="tu-key-aqui"
       - Windows (permanente):
         [System.Environment]::SetEnvironmentVariable('ANTHROPIC_API_KEY', 'tu-key-aqui', 'User')

Uso:
    python preguntar.py "¿cómo gestionan el stop loss en un Gap & Go?"
"""

import sys

from anthropic import Anthropic

from historial import guardar_en_historial
from rag_core import (
    API_KEY,
    MODELO_CLAUDE,
    N_CHUNKS_A_RECUPERAR,
    PROMPT_SISTEMA,
    buscar_contexto,
    cargar_modelo_y_coleccion,
    construir_prompt_usuario,
    verificar_api_key,
)


def main():
    if len(sys.argv) < 2:
        print('Uso: python preguntar.py "tu pregunta aquí"')
        return

    if not verificar_api_key():
        return

    pregunta = " ".join(sys.argv[1:])

    print("Cargando modelo de embeddings...")
    modelo, coleccion = cargar_modelo_y_coleccion()

    if coleccion.count() == 0:
        print("⚠️  La base de datos está vacía. Ejecuta primero indexar_transcripciones.py")
        return

    print(f"Buscando los {N_CHUNKS_A_RECUPERAR} fragmentos más relevantes...")
    contexto = buscar_contexto(pregunta, modelo, coleccion, N_CHUNKS_A_RECUPERAR)

    prompt_usuario = construir_prompt_usuario(pregunta, contexto)

    print("Preguntando a Claude...\n")
    cliente = Anthropic(api_key=API_KEY)  # si API_KEY es None, usa ANTHROPIC_API_KEY del entorno

    respuesta = cliente.messages.create(
        model=MODELO_CLAUDE,
        max_tokens=1200,
        system=PROMPT_SISTEMA,
        messages=[{"role": "user", "content": prompt_usuario}],
    )

    texto_respuesta = "".join(
        bloque.text for bloque in respuesta.content if bloque.type == "text"
    )

    print("=" * 70)
    print(texto_respuesta)
    print("=" * 70)

    print("\nFuentes consultadas:")
    for item in contexto:
        meta = item["metadata"]
        autor = meta.get("autor", "Desconocido")
        print(f"  - {autor} · {meta['video_id']} @ {meta['timestamp_legible']} -> {meta['url_con_timestamp']}")

    guardar_en_historial(pregunta, texto_respuesta, contexto)
    print(f"\n(Guardado en historial_preguntas.json)")


if __name__ == "__main__":
    main()
