"""
DDDreaM-RAG - Lote de preguntas: genera un documento con todas las respuestas
--------------------------------------------------------------------------------
Corre una lista larga de preguntas de un tirón (sin repetir la carga del
modelo cada vez, como pasaría si corrieras preguntar.py N veces seguidas),
y guarda TODO en un único archivo Markdown limpio: pregunta + respuesta,
organizado por bloques.

La configuración, el prompt de sistema y las funciones de búsqueda viven
en rag_core.py (compartido con preguntar.py y app.py).

Uso:
    py -3.12 preguntar_lote.py

Requiere ANTHROPIC_API_KEY configurada (igual que preguntar.py).

Edita la lista PREGUNTAS más abajo para meter tus propias tandas - solo
respeta el formato (bloque, pregunta).
"""

import time

from anthropic import Anthropic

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

# =============================================================================
# CONFIGURACIÓN PROPIA DE ESTE SCRIPT
# =============================================================================
ARCHIVO_SALIDA = "respuestas_lote.md"

# Poné False si no quieres ni siquiera los nombres de los traders citados
# dentro del texto de la respuesta. Esto NO añade la lista técnica de
# fragmentos/timestamps - eso nunca se incluye en el documento final.
INCLUIR_NOTA_DE_FUENTES_AL_FINAL = False

# =============================================================================
# TUS PREGUNTAS, ORGANIZADAS POR BLOQUE
# =============================================================================
PREGUNTAS = [
    ("Ejemplo de bloque", [
        "Pregunta de ejemplo 1",
        "Pregunta de ejemplo 2",
    ]),
]


def main():
    if not verificar_api_key():
        return

    total_preguntas = sum(len(preguntas) for _, preguntas in PREGUNTAS)
    print(f"Cargando modelo de embeddings... (se carga UNA sola vez para las {total_preguntas} preguntas)")
    modelo, coleccion = cargar_modelo_y_coleccion()

    if coleccion.count() == 0:
        print("[!] La base de datos está vacía. Corre indexar_transcripciones.py primero.")
        return

    cliente_claude = Anthropic(api_key=API_KEY)

    lineas_documento = ["# Respuestas del Profesor\n"]

    numero_global = 0
    for titulo_bloque, preguntas_bloque in PREGUNTAS:
        print(f"\n{'='*70}\n{titulo_bloque}\n{'='*70}")
        lineas_documento.append(f"\n## {titulo_bloque}\n")

        for pregunta in preguntas_bloque:
            numero_global += 1
            print(f"[{numero_global}/{total_preguntas}] Preguntando: {pregunta[:70]}...")

            try:
                contexto = buscar_contexto(pregunta, modelo, coleccion, N_CHUNKS_A_RECUPERAR)
                prompt_usuario = construir_prompt_usuario(pregunta, contexto)

                respuesta = cliente_claude.messages.create(
                    model=MODELO_CLAUDE,
                    max_tokens=1200,
                    system=PROMPT_SISTEMA,
                    messages=[{"role": "user", "content": prompt_usuario}],
                )
                texto_respuesta = "".join(
                    b.text for b in respuesta.content if b.type == "text"
                )

                lineas_documento.append(f"### {numero_global}. {pregunta}\n")
                lineas_documento.append(f"{texto_respuesta}\n")

                if INCLUIR_NOTA_DE_FUENTES_AL_FINAL:
                    traders_citados = sorted(set(
                        item["metadata"].get("autor", "Desconocido") for item in contexto
                    ))
                    lineas_documento.append(f"*(Traders consultados para esta pregunta: {', '.join(traders_citados)})*\n")

            except Exception as e:
                print(f"  [!] Error en esta pregunta: {e}")
                lineas_documento.append(f"### {numero_global}. {pregunta}\n")
                lineas_documento.append(f"*[Error al generar esta respuesta: {e}. Puedes reintentarla sola con preguntar.py]*\n")

            time.sleep(0.5)  # pequeña pausa de cortesía entre llamadas

    with open(ARCHIVO_SALIDA, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas_documento))

    print(f"\n{'='*70}")
    print(f"✅ Listo. {total_preguntas} preguntas respondidas.")
    print(f"   Documento guardado en: {ARCHIVO_SALIDA}")
    print(f"{'='*70}")


if __name__ == "__main__":
    main()
