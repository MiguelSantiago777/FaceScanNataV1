import zipfile
from pathlib import Path

from django.contrib import admin, messages
from django.core.files.base import ContentFile
from django.shortcuts import redirect, render
from django.urls import path

from .face_service import FaceIndexingService
from .forms import UploadEmLoteForm
from .models import Evento, FotoEvento, RostoDetectado

EXTENSOES_IMAGEM_VALIDAS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


@admin.action(description="Indexar rostos (DeepFace) nas fotos selecionadas")
def acao_indexar_fotos(modeladmin, request, queryset):
    total_rostos = 0
    total_fotos = 0
    for foto in queryset:
        total_rostos += FaceIndexingService.indexar_foto(foto)
        total_fotos += 1
    messages.success(
        request,
        f"{total_fotos} foto(s) processada(s). {total_rostos} rosto(s) indexado(s)."
    )


@admin.register(Evento)
class EventoAdmin(admin.ModelAdmin):
    list_display = ("nome", "data_evento", "slug", "criado_por")
    prepopulated_fields = {"slug": ("nome",)}
    fields = ("nome", "data_evento", "slug", "logo", "criado_por")


@admin.register(FotoEvento)
class FotoEventoAdmin(admin.ModelAdmin):
    list_display = ("id", "evento", "status_indexacao", "qtd_rostos_detectados", "criado_em")
    list_filter = ("status_indexacao", "evento")
    actions = [acao_indexar_fotos]
    change_list_template = "admin/galeria/fotoevento/change_list.html"

    def save_model(self, request, obj, form, change):
        """Dispara indexação automática ao salvar/subir foto via Admin."""
        is_new = obj.pk is None
        if not obj.enviada_por_id:
            obj.enviada_por = request.user
        super().save_model(request, obj, form, change)

        if is_new or "imagem" in form.changed_data:
            FaceIndexingService.indexar_foto(obj)

    def get_urls(self):
        urls = super().get_urls()
        urls_extras = [
            path(
                "upload-em-lote/",
                self.admin_site.admin_view(self.upload_em_lote),
                name="galeria_fotoevento_upload_em_lote",
            ),
        ]
        return urls_extras + urls

    def upload_em_lote(self, request):
        """Tela customizada para subir várias fotos de uma vez (fotos soltas ou um .zip)."""
        if request.method == "POST":
            form = UploadEmLoteForm(request.POST, request.FILES)
            if form.is_valid():
                evento = form.cleaned_data["evento"]
                arquivos = request.FILES.getlist("fotos")
                arquivo_zip = form.cleaned_data.get("arquivo_zip")

                total_fotos = 0
                total_rostos = 0
                erros = 0
                ignorados = 0

                # --- Caso 1: fotos individuais selecionadas ---
                for arquivo in arquivos:
                    foto = FotoEvento.objects.create(
                        evento=evento,
                        imagem=arquivo,
                        enviada_por=request.user,
                    )
                    n_rostos = FaceIndexingService.indexar_foto(foto)
                    total_fotos += 1
                    total_rostos += n_rostos
                    if foto.status_indexacao == FotoEvento.StatusIndexacao.ERRO:
                        erros += 1

                # --- Caso 2: arquivo .zip enviado ---
                if arquivo_zip:
                    try:
                        with zipfile.ZipFile(arquivo_zip) as zf:
                            for nome_interno in zf.namelist():
                                # Ignora pastas, arquivos ocultos e lixo de sistema (macOS/Windows)
                                if nome_interno.endswith("/"):
                                    continue
                                nome_base = Path(nome_interno).name
                                if nome_base.startswith(".") or "__MACOSX" in nome_interno:
                                    continue

                                extensao = Path(nome_base).suffix.lower()
                                if extensao not in EXTENSOES_IMAGEM_VALIDAS:
                                    ignorados += 1
                                    continue

                                conteudo = zf.read(nome_interno)
                                foto = FotoEvento(
                                    evento=evento,
                                    enviada_por=request.user,
                                )
                                foto.imagem.save(nome_base, ContentFile(conteudo), save=True)

                                n_rostos = FaceIndexingService.indexar_foto(foto)
                                total_fotos += 1
                                total_rostos += n_rostos
                                if foto.status_indexacao == FotoEvento.StatusIndexacao.ERRO:
                                    erros += 1
                    except zipfile.BadZipFile:
                        messages.error(request, "O arquivo enviado não é um .zip válido.")
                        return redirect(".")

                if total_fotos == 0:
                    messages.warning(request, "Nenhuma foto válida foi encontrada para importar.")
                else:
                    texto = (
                        f"{total_fotos} foto(s) enviada(s) e processada(s). "
                        f"{total_rostos} rosto(s) detectado(s) no total."
                    )
                    if ignorados:
                        texto += f" {ignorados} arquivo(s) dentro do zip foram ignorados (não eram imagens)."
                    if erros:
                        texto += f" {erros} foto(s) tiveram erro no processamento."
                        messages.warning(request, texto)
                    else:
                        messages.success(request, texto)

                return redirect("..")
        else:
            form = UploadEmLoteForm()

        context = {
            **self.admin_site.each_context(request),
            "form": form,
            "title": "Upload em lote de fotos",
            "opts": self.model._meta,
        }
        return render(request, "admin/galeria/fotoevento/upload_em_lote.html", context)


@admin.register(RostoDetectado)
class RostoDetectadoAdmin(admin.ModelAdmin):
    list_display = ("id", "foto", "modelo_embedding", "confianca_deteccao")
    list_filter = ("modelo_embedding",)
