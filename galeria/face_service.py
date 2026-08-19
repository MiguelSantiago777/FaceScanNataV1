import logging
from dataclasses import dataclass
from typing import List, Optional

import numpy as np
from deepface import DeepFace
from django.db import transaction

from .models import FotoEvento, RostoDetectado

logger = logging.getLogger(__name__)

MODEL_NAME = "Facenet"          # embedding de 128 dimensões
DETECTOR_BACKEND = "retinaface"  # bom equilíbrio precisão/robustez
SIMILARITY_THRESHOLD = 0.68      # cosine similarity mínima para considerar "match" (mais rígido = menos falso positivo)
CONFIANCA_MINIMA_INDEXACAO = 0.80  # ignora rostos detectados com baixa confiança (borrados, de perfil, etc.)
CONFIANCA_MINIMA_SELFIE = 0.80     # exige uma selfie com rosto bem nítido/de frente


@dataclass
class MatchResult:
    foto_id: int
    rosto_id: int
    similaridade: float


class FaceIndexingService:
    """Responsável por detectar rostos em fotos do evento e persistir embeddings."""

    @staticmethod
    def indexar_foto(foto: FotoEvento) -> int:
        """
        Detecta todos os rostos em uma FotoEvento, gera embeddings e salva.
        Retorna a quantidade de rostos indexados.
        """
        foto.status_indexacao = FotoEvento.StatusIndexacao.PROCESSANDO
        foto.save(update_fields=["status_indexacao"])

        try:
            representacoes = DeepFace.represent(
                img_path=foto.imagem.path,
                model_name=MODEL_NAME,
                detector_backend=DETECTOR_BACKEND,
                enforce_detection=False,
                align=True,
            )
        except Exception:
            logger.exception("Falha ao indexar foto %s", foto.id)
            foto.status_indexacao = FotoEvento.StatusIndexacao.ERRO
            foto.save(update_fields=["status_indexacao"])
            return 0

        # Filtra falsos positivos de baixa confiança (rosto borrado, de perfil, etc.
        # que geram embeddings ruins e causam matches incorretos depois)
        representacoes = [
            r for r in representacoes
            if r.get("face_confidence", 1.0) >= CONFIANCA_MINIMA_INDEXACAO
        ]

        with transaction.atomic():
            RostoDetectado.objects.filter(foto=foto).delete()

            objs = []
            for r in representacoes:
                area = r.get("facial_area", {})
                objs.append(RostoDetectado(
                    foto=foto,
                    embedding=r["embedding"],
                    modelo_embedding=MODEL_NAME,
                    dimensao=len(r["embedding"]),
                    box_x=area.get("x", 0),
                    box_y=area.get("y", 0),
                    box_w=area.get("w", 0),
                    box_h=area.get("h", 0),
                    confianca_deteccao=r.get("face_confidence"),
                ))
            RostoDetectado.objects.bulk_create(objs)

            foto.qtd_rostos_detectados = len(objs)
            foto.status_indexacao = FotoEvento.StatusIndexacao.CONCLUIDO
            foto.save(update_fields=["qtd_rostos_detectados", "status_indexacao"])

        return len(objs)

    @staticmethod
    def indexar_evento(evento_id: int) -> dict:
        """Indexa todas as fotos pendentes/erradas de um evento."""
        fotos = FotoEvento.objects.filter(
            evento_id=evento_id,
            status_indexacao__in=[
                FotoEvento.StatusIndexacao.PENDENTE,
                FotoEvento.StatusIndexacao.ERRO,
            ],
        )
        resultado = {"total_fotos": 0, "total_rostos": 0, "erros": 0}
        for foto in fotos:
            n = FaceIndexingService.indexar_foto(foto)
            resultado["total_fotos"] += 1
            resultado["total_rostos"] += n
            if foto.status_indexacao == FotoEvento.StatusIndexacao.ERRO:
                resultado["erros"] += 1
        return resultado


class FaceSearchService:
    """Responsável por buscar fotos a partir de uma selfie do visitante."""

    @staticmethod
    def _gerar_embedding_selfie(caminho_imagem: str) -> Optional[np.ndarray]:
        try:
            representacoes = DeepFace.represent(
                img_path=caminho_imagem,
                model_name=MODEL_NAME,
                detector_backend=DETECTOR_BACKEND,
                enforce_detection=True,  # selfie deve ter rosto claro
                align=True,
            )
        except Exception:
            logger.exception("Nenhum rosto detectado na selfie")
            return None

        if not representacoes:
            return None

        # Usa o rosto de maior confiança/área (selfie deve ter 1 rosto principal)
        melhor = max(representacoes, key=lambda r: r.get("face_confidence", 0))

        if melhor.get("face_confidence", 0) < CONFIANCA_MINIMA_SELFIE:
            logger.info("Selfie com confiança de detecção baixa (%.2f), rejeitada", melhor.get("face_confidence", 0))
            return None

        return np.array(melhor["embedding"], dtype=np.float32)

    @staticmethod
    def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
        a_norm = a / (np.linalg.norm(a) + 1e-10)
        b_norm = b / (np.linalg.norm(b) + 1e-10)
        return float(np.dot(a_norm, b_norm))

    @staticmethod
    def buscar_fotos_por_selfie(
        caminho_selfie: str,
        evento_id: int,
        threshold: float = SIMILARITY_THRESHOLD,
        limite: int = 100,
    ) -> List[MatchResult]:
        """
        Gera embedding da selfie e compara (cosseno) com todos os
        RostoDetectado do evento. Retorna lista ordenada por similaridade.
        """
        embedding_selfie = FaceSearchService._gerar_embedding_selfie(caminho_selfie)
        if embedding_selfie is None:
            return []

        candidatos = RostoDetectado.objects.filter(
            foto__evento_id=evento_id,
            foto__status_indexacao=FotoEvento.StatusIndexacao.CONCLUIDO,
        ).select_related("foto")

        resultados: List[MatchResult] = []
        for rosto in candidatos:
            vetor_db = np.array(rosto.embedding, dtype=np.float32)
            sim = FaceSearchService._cosine_similarity(embedding_selfie, vetor_db)
            if sim >= threshold:
                resultados.append(MatchResult(
                    foto_id=rosto.foto_id,
                    rosto_id=rosto.id,
                    similaridade=round(sim, 4),
                ))

        resultados.sort(key=lambda r: r.similaridade, reverse=True)

        # Deduplica por foto_id mantendo maior score (foto pode ter N rostos)
        vistos = {}
        for r in resultados:
            if r.foto_id not in vistos or r.similaridade > vistos[r.foto_id].similaridade:
                vistos[r.foto_id] = r

        return sorted(vistos.values(), key=lambda r: r.similaridade, reverse=True)[:limite]


# --- Nota de performance (produção) ---
# Para álbuns grandes, o loop em Python fica O(n). Migrar para pgvector com
# índice ivfflat/hnsw permite: RostoDetectado.objects.order_by(
#   CosineDistance("embedding", vetor_selfie))[:limite] no banco.
