from django.db.models.signals import post_save
from django.dispatch import receiver

from .face_service import FaceIndexingService
from .models import FotoEvento

# NOTA: a indexação automática já está implementada via save_model()
# em admin.py. Este signal é uma alternativa/redundância opcional —
# caso ative, remova a chamada equivalente em admin.py para não
# indexar a mesma foto duas vezes.

# @receiver(post_save, sender=FotoEvento)
# def indexar_foto_ao_criar(sender, instance, created, **kwargs):
#     if created and instance.status_indexacao == FotoEvento.StatusIndexacao.PENDENTE:
#         FaceIndexingService.indexar_foto(instance)
