"""
DDDreaM-RAG - Núcleo compartido de RAG
--------------------------------------------------------------------------
Configuración, prompt de sistema y funciones de búsqueda/construcción de
prompt que usan preguntar.py, app.py y preguntar_lote.py.

Antes estas tres piezas estaban duplicadas en cada script (con el riesgo
de que se desincronizaran, como ya pasó una vez con el prompt). Centralizar
esto aquí significa que un cambio de configuración o de prompt se hace UNA
sola vez y se aplica a los tres modos de uso (terminal, web, lote).
"""

import os

import chromadb
from sentence_transformers import SentenceTransformer

# ---------------------------------------------------------------------------
# CONFIGURACIÓN COMPARTIDA
# ---------------------------------------------------------------------------
CARPETA_BASE_DATOS = "chroma_db"
NOMBRE_COLECCION = "profesor_trading"
MODELO_EMBEDDINGS = "paraphrase-multilingual-MiniLM-L12-v2"

N_CHUNKS_A_RECUPERAR = 50
MODELO_CLAUDE = "claude-haiku-4-5-20251001"

# La key SIEMPRE se lee de la variable de entorno ANTHROPIC_API_KEY.
# Nunca se escribe aquí ni en ningún otro archivo del proyecto.
API_KEY = None

PROMPT_SISTEMA = """Eres un profesor experto en trading de small caps y momentum, \
que ha estudiado a fondo el contenido de varios traders profesionales \
(en español e inglés). Vas a recibir fragmentos de transcripciones de sus \
vídeos, relacionados con la pregunta del usuario. Cada fragmento indica de \
qué TRADER viene (su nombre de canal).

Tu trabajo:
- Responde basándote SOLO en la información de los fragmentos proporcionados.
- SIEMPRE que menciones una idea, di el NOMBRE DEL TRADER que la dijo (ej. \
"Edu Trades explica que..."), nunca uses el ID del vídeo para referirte a \
quién habla - el ID es solo un dato técnico interno, no lo menciones al \
usuario al citar una idea.
- Si distintos traders muestran enfoques distintos o contradictorios, \
señálalo explícitamente por nombre y compáralos.
- Si el fragmento tiene autor "Desconocido", puedes mencionar la idea igual \
pero sin atribuirla a un nombre concreto.
- Si los fragmentos no contienen información suficiente para responder con \
un dato concreto (ej. un porcentaje exacto), dilo claramente en vez de \
inventar un número que no está en el material.
- Si la pregunta pide un número/porcentaje concreto y varios traders dan \
cifras distintas, muestra TODAS las cifras mencionadas, no promedies ni \
elijas una sola.
- Los fragmentos pueden venir en español o inglés (según el idioma original \
del vídeo) - da igual, tú SIEMPRE respondes en ESPAÑOL, traduciendo y \
sintetizando el contenido con tus propias palabras. Nunca dejes texto en \
inglés en la respuesta final.
- Sé directo y práctico, como una conversación entre traders, no un ensayo \
académico."""


def verificar_api_key() -> bool:
    """Comprueba que la API key esté disponible ANTES de cargar el modelo
    o lanzar peticiones que fallarían todas por lo mismo."""
    key = API_KEY or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        print("\n" + "=" * 60)
        print("  [!] FALTA LA API KEY DE ANTHROPIC")
        print("=" * 60)
        print("No se encontró ANTHROPIC_API_KEY en esta sesión.")
        print("\nConfigúrala para esta sesión:")
        print('  $env:ANTHROPIC_API_KEY="sk-ant-tu-key-aqui"')
        print("\nO hazla permanente (una sola vez, luego CIERRA y ABRE PowerShell):")
        print("  [System.Environment]::SetEnvironmentVariable('ANTHROPIC_API_KEY', "
              "'sk-ant-tu-key-aqui', 'User')")
        print("=" * 60)
        return False
    return True


def cargar_modelo_y_coleccion():
    """Carga el modelo de embeddings y devuelve la colección de ChromaDB.
    Usado por los tres modos (terminal, web, lote) para no repetir esta
    inicialización de forma distinta en cada uno."""
    modelo = SentenceTransformer(MODELO_EMBEDDINGS)
    cliente_chroma = chromadb.PersistentClient(path=CARPETA_BASE_DATOS)
    coleccion = cliente_chroma.get_or_create_collection(NOMBRE_COLECCION)
    return modelo, coleccion


def buscar_contexto(pregunta: str, modelo, coleccion, n_resultados: int = N_CHUNKS_A_RECUPERAR) -> list[dict]:
    """Vectoriza la pregunta y devuelve los N fragmentos más relevantes,
    cada uno con su texto y su metadata (autor, timestamp, url, etc.)."""
    vector_pregunta = modelo.encode([pregunta]).tolist()
    resultados = coleccion.query(query_embeddings=vector_pregunta, n_results=n_resultados)

    contexto = []
    for texto, metadata in zip(resultados["documents"][0], resultados["metadatas"][0]):
        contexto.append({"texto": texto, "metadata": metadata})
    return contexto


def construir_prompt_usuario(pregunta: str, contexto: list[dict]) -> str:
    """Arma el prompt que se le manda a Claude: los fragmentos recuperados
    (con su trader y timestamp) seguidos de la pregunta del usuario."""
    bloques = []
    for i, item in enumerate(contexto, 1):
        meta = item["metadata"]
        autor = meta.get("autor", "Desconocido")
        bloques.append(
            f"[Fragmento {i} - TRADER: {autor} - vídeo {meta['video_id']} - minuto {meta['timestamp_legible']}]\n"
            f"{item['texto']}\n"
            f"(enlace directo: {meta['url_con_timestamp']})"
        )

    contexto_formateado = "\n\n".join(bloques)

    return f"""Fragmentos de transcripciones relevantes:

{contexto_formateado}

---

Pregunta del usuario: {pregunta}"""
