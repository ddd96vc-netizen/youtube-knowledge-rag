# YouTube Knowledge RAG — Sistema de consulta semántica sobre contenido formativo en vídeo

Convierte cientos de horas de vídeo disperso en una base de conocimiento consultable en lenguaje
natural, con atribución de autoría y trazabilidad al segundo exacto del vídeo original.

Funciona con **cualquier temática**: basta con indicar los canales de YouTube a indexar. El caso de
uso con el que se ha validado a escala es contenido formativo sobre mercados financieros, pero el
sistema es agnóstico al dominio.

**Stack:** Python 3.12 · ChromaDB · sentence-transformers · Anthropic API · Flask · yt-dlp

---

## El problema

Hay disciplinas enteras cuyo mejor material formativo vive en vídeo: cientos de horas repartidas
entre varios divulgadores, a menudo en directos de una a diez horas. Ese formato tiene tres
problemas para quien quiere estudiarlo en serio:

1. **No escala.** Revisar cientos o miles de vídeos para localizar todas las menciones de un
   concepto es inabordable manualmente.
2. **La búsqueda por texto no basta.** Buscar "stop loss" no encuentra "corta la pérdida rápido"
   ni "sal en cuanto veas debilidad", aunque sea exactamente la misma idea.
3. **Se pierde el contraste.** El valor real no está en lo que dice *un* divulgador, sino en dónde
   coinciden y dónde discrepan varios.

El tercer punto es el que motivó el proyecto: no se buscaba un buscador, sino poder preguntar
*"¿en qué se contradicen estos autores sobre este concepto?"* y obtener una respuesta con fuentes.

## La solución

Un pipeline que ingesta transcripciones, las indexa por significado y responde preguntas
sintetizando lo que dicen los distintos autores, citando siempre la fuente.

```
Canales YouTube  →  Transcripciones  →  Chunking  →  Embeddings  →  ChromaDB
                                                                        ↓
        Respuesta sintetizada  ←  Claude (LLM)  ←  Top-K fragmentos relevantes
              + autor + timestamp + enlace directo al minuto
```

**Decisión de diseño clave:** el LLM no "aprende" el contenido (no hay fine-tuning). Actúa como
capa de síntesis sobre fragmentos recuperados, con instrucciones estrictas de no aportar
conocimiento externo. Esto mantiene las respuestas ancladas al material real y verificable.

---

## Funcionalidades

| Funcionalidad | Descripción |
|---|---|
| **Ingesta por canal** | Se indica una lista de canales; el sistema descubre y procesa todos sus vídeos automáticamente |
| **Búsqueda semántica multilingüe** | Encuentra conceptos equivalentes en español e inglés, aunque la formulación sea distinta |
| **Atribución de autoría** | Cada fragmento conserva su autor de origen; las respuestas citan quién dijo qué |
| **Trazabilidad** | Cada afirmación enlaza al segundo exacto del vídeo fuente |
| **Indexado incremental** | Reprocesa solo lo nuevo; añadir vídeos no implica reconstruir la base |
| **Reanudación tras fallo** | El proceso detecta lo ya completado y retoma donde se quedó |
| **Modo lote** | Ejecuta baterías de preguntas y genera un informe consolidado |
| **Historial persistente** | Consultas anteriores quedan guardadas y son recuperables sin coste de API |
| **Interfaz web** | Cliente Flask con chat y enlaces a las fuentes |

---

## Arquitectura

### Ingesta
`yt-dlp` enumera los vídeos de cada canal (solo metadatos, sin descargar contenido) y
`youtube-transcript-api` obtiene los subtítulos existentes. No se descarga vídeo ni audio: el
coste computacional y de red se reduce a texto plano.

### Segmentación (chunking)
Los subtítulos llegan en fragmentos de pocos segundos, demasiado cortos para tener sentido
aislados. Se agrupan en bloques de ~30-45 segundos de habla, **con solapamiento entre bloques
consecutivos** para evitar que una idea quede partida justo en un corte y se pierda en la
búsqueda.

### Vectorización
Modelo `paraphrase-multilingual-MiniLM-L12-v2` ejecutado **en local**. Elegido por tres razones:
es multilingüe (el corpus mezcla idiomas), es ligero (funciona sin GPU) y su ejecución local
mantiene el coste de indexación en cero, independientemente del volumen.

### Almacenamiento
ChromaDB en modo persistente local. Cada fragmento guarda su vector junto con metadatos:
identificador de vídeo, autor, canal, marca de tiempo y URL con el segundo exacto.

### Recuperación y generación
La pregunta se vectoriza con el mismo modelo, se recuperan los K fragmentos más próximos y se
envían a Claude junto con instrucciones que exigen: responder solo con el material aportado,
atribuir cada idea a su autor, señalar explícitamente las discrepancias entre autores y declarar
la ausencia de información en lugar de inventarla.

---

## Problemas técnicos resueltos

Los que más tiempo consumieron y qué se aprendió de cada uno:

**Bloqueo de IP por parte de YouTube**
Las peticiones masivas activan medidas antiabuso. Se implementó control de ritmo con pausas
aleatorias (no fijas, para no exhibir un patrón regular), diferenciación entre fallos permanentes
(vídeo privado, subtítulos deshabilitados → se registran y no se reintentan) y fallos por bloqueo
(→ el proceso se detiene limpiamente en lugar de quemar intentos). Al relanzar, el estado en disco
permite retomar sin repetir trabajo.

**Límite de variables de SQLite**
Al superar los ~20.000 fragmentos, la comprobación de duplicados —implementada como una única
consulta de todos los identificadores— superó el límite de parámetros de SQLite. Se rediseñó a
consultas acotadas por vídeo y lectura paginada. Es un ejemplo claro de código correcto a pequeña
escala que se rompe al crecer el volumen.

**Cambio de API en dependencia externa**
`youtube-transcript-api` migró de métodos estáticos a instanciación en su versión 1.x, rompiendo
la implementación inicial. Diagnosticado leyendo el error real y verificando la interfaz actual de
la librería.

**Actualización de metadatos sin recalcular vectores**
La atribución de autoría se añadió cuando ya había miles de fragmentos indexados sin ese dato.
Como el vector no depende del autor (es un metadato adjunto, no parte del contenido vectorizado),
se actualizaron los metadatos in situ en lugar de reindexar: segundos en vez de minutos de cómputo.

**Calidad variable de la fuente**
Los subtítulos automáticos transcriben mal terminología técnica en inglés dentro de discurso en
español. El sistema no lo oculta: cuando el fragmento es ambiguo, la respuesta lo refleja como tal.
Se prefirió transparencia sobre falsa precisión.

**Conflicto de intérpretes de Python**
El entorno tenía varias instalaciones de Python (una de ellas sin `pip`), lo que provocaba que las
dependencias se instalaran en un intérprete distinto al de ejecución. Resuelto fijando el
intérprete explícitamente mediante el lanzador de Windows.

---

## Coste

| Operación | Coste |
|---|---|
| Descarga e indexación de vídeos | 0 € (todo local) |
| Consulta individual | fracciones de céntimo |
| Batería de 20 preguntas | ~0,30 € |

El volumen de la base no afecta al coste por consulta: se recupera siempre un número fijo de
fragmentos, con independencia del tamaño total del corpus.

---

## Estructura del repositorio

```
rag_core.py                   # Núcleo compartido: configuración, prompt y funciones de RAG
agregar_canales.py            # Ingesta completa por canal (descarga + autoría + indexado)
descargar_transcripciones.py  # Descarga de transcripciones con control de ritmo
detectar_autores.py           # Resolución de autoría vía metadatos de canal
indexar_transcripciones.py    # Segmentación, vectorización e indexado incremental
actualizar_autores_chroma.py  # Actualización de metadatos sin recalcular vectores
preguntar.py                  # Consulta individual por línea de comandos
preguntar_lote.py             # Ejecución de baterías de preguntas → informe
buscar_historial.py           # Búsqueda sobre consultas anteriores (sin coste de API)
historial.py                  # Módulo de persistencia del historial
app.py + templates/           # Interfaz web (Flask)
```

Los tres modos de consulta (línea de comandos, web y lote) comparten `rag_core.py`, de forma que
la configuración y el prompt del sistema se definen en un único lugar.

## Uso

```bash
pip install -r requirements.txt

# 1. Configurar la clave de API como variable de entorno (ANTHROPIC_API_KEY)
# 2. Definir los canales a indexar en agregar_canales.py
python agregar_canales.py

# Consultar
python preguntar.py "tu pregunta"

# O interfaz web
python app.py
```

### Adaptarlo a otra temática

El sistema no está acoplado a ningún dominio. Para usarlo con otro tipo de contenido:

1. Sustituir los canales en `agregar_canales.py`.
2. Ajustar `PROMPT_SISTEMA` en `rag_core.py` para describir el rol y las reglas de respuesta
   adecuadas a esa temática.

El resto del pipeline —ingesta, segmentación, vectorización, recuperación— funciona igual.

---

## Escala de la validación

- 2.300+ vídeos procesados
- 114.000+ fragmentos indexados
- Múltiples autores en español e inglés

## Limitaciones conocidas

Documentadas deliberadamente, porque condicionan la interpretación de los resultados:

- La calidad de la respuesta está acotada por la de los subtítulos automáticos.
- La recuperación por similitud es representativa, no exhaustiva: un fragmento relevante formulado
  de forma muy distinta puede quedar fuera del top-K.
- La distribución desigual de contenido entre autores sesga las respuestas hacia quien más
  material tiene indexado.
- Solo se procesa el audio transcrito: la información visual del vídeo (gráficos, diagramas,
  texto en pantalla) no se captura.
- El historial en JSON plano se degrada al acumular miles de entradas; migrarlo a SQLite es una
  mejora pendiente.
- El sistema sintetiza y organiza contenido de terceros; no valida ni respalda su exactitud.

## Nota

Herramienta de estudio y consulta documental sobre material de terceros. No sustituye al criterio
propio ni constituye asesoramiento profesional de ningún tipo.
