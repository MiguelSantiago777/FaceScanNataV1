from django.contrib.auth.models import User
from django.db import models


class Evento(models.Model):
    nome = models.CharField(max_length=255)
    data_evento = models.DateField()
    slug = models.SlugField(unique=True)
    logo = models.ImageField(upload_to="eventos/logos/", null=True, blank=True)
    criado_por = models.ForeignKey(User, on_delete=models.PROTECT)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data_evento"]

    def __str__(self):
        return self.nome


class FotoEvento(models.Model):
    class StatusIndexacao(models.TextChoices):
        PENDENTE = "PENDENTE", "Pendente"
        PROCESSANDO = "PROCESSANDO", "Processando"
        CONCLUIDO = "CONCLUIDO", "Concluído"
        ERRO = "ERRO", "Erro"

    evento = models.ForeignKey(Evento, on_delete=models.CASCADE, related_name="fotos")
    imagem = models.ImageField(upload_to="eventos/%Y/%m/")
    thumbnail = models.ImageField(upload_to="eventos/thumbs/%Y/%m/", null=True, blank=True)
    enviada_por = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    status_indexacao = models.CharField(
        max_length=20, choices=StatusIndexacao.choices, default=StatusIndexacao.PENDENTE
    )
    qtd_rostos_detectados = models.PositiveIntegerField(default=0)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["status_indexacao"])]

    def __str__(self):
        return f"Foto {self.id} - {self.evento.nome}"


class RostoDetectado(models.Model):
    """
    Um registro por rosto detectado em uma foto.
    Uma foto pode gerar N registros (N pessoas na foto).
    """
    foto = models.ForeignKey(FotoEvento, on_delete=models.CASCADE, related_name="rostos")

    # Embedding serializado. Se usar pgvector, trocar por VectorField (django-pgvector).
    embedding = models.JSONField()
    modelo_embedding = models.CharField(max_length=50, default="Facenet")
    dimensao = models.PositiveSmallIntegerField(default=128)

    # Bounding box (útil para crop/preview futuro)
    box_x = models.IntegerField()
    box_y = models.IntegerField()
    box_w = models.IntegerField()
    box_h = models.IntegerField()
    confianca_deteccao = models.FloatField(null=True, blank=True)

    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["foto"])]

    def __str__(self):
        return f"Rosto {self.id} da Foto {self.foto_id}"


# --- Alternativa recomendada se pgvector estiver disponível ---
# from pgvector.django import VectorField
# class RostoDetectado(models.Model):
#     ...
#     embedding = VectorField(dimensions=128)
