"""Herramienta del agente: el modelo de identificación de Musiq.

`identificar_por_letra` llama al mismo Predictor que atiende POST /api/predict (TF-IDF + Naive
Bayes entrenado con las letras del catálogo) y devuelve sus 5 candidatas reales. A cada una le
agrega las palabras de la consulta que aparecen en su letra: es la evidencia que usa el
verificador, sin mandar letras al LLM (tienen derechos de autor).
"""

from dataclasses import dataclass

import numpy as np
from sklearn.preprocessing import normalize
from spacy.lang.es.stop_words import STOP_WORDS

from src.nlp.normalizacion import quitar_tildes


class ServicioError(Exception):
    """El servicio de predicción no está cargado o falló."""


@dataclass
class Candidata:
    titulo: str
    artista: str
    probabilidad: float
    palabras_en_comun: list[str]


class IndiceLetras:
    """Qué palabras de una consulta aparecen en la letra de cada canción.

    Usa los mismos vectores TF-IDF del modelo: una palabra cuenta si está en la letra, no es una
    palabra vacía del español («tus», «nada», «después») y no es de las muy comunes (idf bajo,
    aparece en más del ~5 % de los fragmentos). Las vacías no dicen nada del tema y engañaban
    al verificador.
    """

    IDF_MINIMO = 4.0
    VACIAS = {quitar_tildes(p) for p in STOP_WORDS}

    def __init__(self, predictor):
        self.prep = predictor.pipeline.named_steps["prep"]
        tfidf = predictor.pipeline.named_steps["tfidf"]
        self.vocabulario = tfidf.vocabulary_
        self.idf = tfidf.idf_
        self.indice_de = {}
        filas = []
        for i, (clave, datos) in enumerate(predictor.catalogo.items()):
            self.indice_de[(datos["titulo"], datos["artista"])] = i
            filas.append(np.asarray(predictor.vectores[predictor._indices[clave]].mean(axis=0)))
        self.centroides = normalize(np.vstack(filas))

    def palabras_en_comun(self, consulta: str, titulo: str, artista: str) -> list[str]:
        fila = self.indice_de.get((titulo, artista))
        if fila is None:
            return []
        centroide = self.centroides[fila]
        encontradas = []
        for palabra in dict.fromkeys(consulta.lower().split()):
            palabra = palabra.strip(".,;:¡!¿?\"'")
            if len(palabra) < 3 or quitar_tildes(palabra) in self.VACIAS:
                continue
            termino = self.prep.procesar(palabra).strip()
            j = self.vocabulario.get(termino)
            if j is not None and centroide[j] > 0 and self.idf[j] >= self.IDF_MINIMO:
                encontradas.append(palabra)
        return encontradas


class HerramientaIdentificar:
    nombre = "identificar_por_letra"
    descripcion = (
        "Recibe una frase en español y devuelve las 5 canciones del catálogo cuya letra más se "
        "parece, con la probabilidad del modelo y las palabras de la frase que aparecen en cada "
        "letra. No conoce ritmo, género, año ni audio: solo letras."
    )

    def __init__(self, servicio, indice=None):
        self.servicio = servicio
        self._indice = indice
        self.llamadas = 0

    @property
    def indice(self):
        if self._indice is None:
            self._indice = IndiceLetras(self.servicio)
        return self._indice

    def ejecutar(self, consulta: str) -> list[Candidata]:
        self.llamadas += 1
        if self.servicio is None:
            raise ServicioError("El modelo de identificación no está cargado")
        try:
            resultado = self.servicio.predecir(consulta)
        except Exception as error:  # noqa: BLE001 - cualquier falla del servicio se informa igual
            raise ServicioError(f"El modelo de identificación falló: {error}") from error
        return [
            Candidata(
                titulo=c["titulo"],
                artista=c["artista"],
                probabilidad=round(float(c["probabilidad"]), 4),
                palabras_en_comun=self.indice.palabras_en_comun(
                    consulta, c["titulo"], c["artista"]
                ),
            )
            for c in resultado["candidatas"]
        ]
