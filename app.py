"""
DDDreaM-RAG - Paso 4: Interfaz web (Flask)
--------------------------------------------------------------------------
Monta el mismo pipeline de preguntar.py pero como una pequeña app web,
para no tener que usar la terminal cada vez que quieras preguntarle
algo a tu "profesor".

La configuración, el prompt de sistema y las funciones de búsqueda viven
en rag_core.py (compartido con preguntar.py y preguntar_lote.py).

Instalación necesaria (una sola vez):
    pip install flask --break-system-packages

Requiere que ya hayas corrido antes:
    1. descargar_transcripciones.py (o agregar_canales.py)
    2. indexar_transcripciones.py

Y que tengas configurada tu ANTHROPIC_API_KEY (ver preguntar.py para detalles).

Uso:
    python app.py
    -> abre http://localhost:5050 en el navegador
"""

import os

from anthropic import Anthropic
from flask import Flask, jsonify, render_template, request

from historial import guardar_en_historial, _cargar_autores
from rag_core import (
    API_KEY,
    MODELO_CLAUDE,
    N_CHUNKS_A_RECUPERAR,
    PROMPT_SISTEMA,
    buscar_contexto,
    cargar_modelo_y_coleccion,
    construir_prompt_usuario,
)

# ---------------------------------------------------------------------------
# INICIALIZACIÓN (se carga una vez, al arrancar el servidor)
# ---------------------------------------------------------------------------
app = Flask(__name__)

if not (API_KEY or os.environ.get("ANTHROPIC_API_KEY")):
    print("\n" + "=" * 60)
    print("  [!] AVISO: no se encontró ANTHROPIC_API_KEY")
    print("=" * 60)
    print("El servidor va a arrancar, pero CUALQUIER pregunta va a fallar")
    print("hasta que configures la key:")
    print('  $env:ANTHROPIC_API_KEY="sk-ant-tu-key-aqui"')
    print("(y reinicia este script después de configurarla)")
    print("=" * 60 + "\n")

print("Cargando modelo de embeddings... (puede tardar un poco la primera vez)")
modelo_embeddings, coleccion = cargar_modelo_y_coleccion()

cliente_claude = Anthropic(api_key=API_KEY)

print(f"Listo. {coleccion.count()} chunks indexados en la base de datos.")


# ---------------------------------------------------------------------------
# RUTAS
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("chat.html", total_chunks=coleccion.count())


@app.route("/api/stats")
def stats():
    return jsonify({"total_chunks": coleccion.count()})


@app.route("/api/preguntar", methods=["POST"])
def preguntar():
    data = request.get_json(silent=True) or {}
    pregunta = data.get("pregunta", "").strip()

    if not pregunta:
        return jsonify({"error": "La pregunta está vacía."}), 400

    if coleccion.count() == 0:
        return jsonify({
            "error": "La base de datos está vacía. Ejecuta indexar_transcripciones.py primero."
        }), 400

    contexto = buscar_contexto(pregunta, modelo_embeddings, coleccion, N_CHUNKS_A_RECUPERAR)
    prompt_usuario = construir_prompt_usuario(pregunta, contexto)

    try:
        respuesta = cliente_claude.messages.create(
            model=MODELO_CLAUDE,
            max_tokens=1200,
            system=PROMPT_SISTEMA,
            messages=[{"role": "user", "content": prompt_usuario}],
        )
    except Exception as e:
        return jsonify({"error": f"Error llamando a la API de Claude: {e}"}), 500

    texto_respuesta = "".join(
        bloque.text for bloque in respuesta.content if bloque.type == "text"
    )

    autores = _cargar_autores()
    fuentes = [
        {
            "video_id": item["metadata"]["video_id"],
            "autor": item["metadata"].get("autor") or autores.get(item["metadata"]["video_id"], {}).get("nombre"),
            "timestamp": item["metadata"]["timestamp_legible"],
            "url": item["metadata"]["url_con_timestamp"],
        }
        for item in contexto
    ]

    guardar_en_historial(pregunta, texto_respuesta, contexto)

    return jsonify({"respuesta": texto_respuesta, "fuentes": fuentes})


if __name__ == "__main__":
    app.run(debug=True, port=5000)
