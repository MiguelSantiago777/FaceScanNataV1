import os
import tempfile

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .face_service import FaceSearchService
from .models import Evento, FotoEvento


@require_GET
def home(request):
    """Página inicial: lista todos os eventos em cards para o visitante escolher."""
    eventos = Evento.objects.all().order_by("-data_evento")
    return render(request, "galeria/home.html", {"eventos": eventos})


@require_GET
def galeria_evento(request, evento_slug):
    """Renderiza a página pública da galeria de um evento."""
    evento = get_object_or_404(Evento, slug=evento_slug)
    fotos = FotoEvento.objects.filter(
        evento=evento,
        status_indexacao=FotoEvento.StatusIndexacao.CONCLUIDO,
    ).order_by("-criado_em")

    return render(request, "galeria/galeria.html", {
        "evento": evento,
        "fotos": fotos,
    })


@csrf_exempt
@require_POST
def buscar_por_selfie(request, evento_slug):
    """
    Recebe multipart/form-data com campo 'selfie'.
    Retorna JSON com as fotos do evento em que o visitante aparece.
    """
    evento = get_object_or_404(Evento, slug=evento_slug)

    selfie = request.FILES.get("selfie")
    if not selfie:
        return JsonResponse({"erro": "Nenhuma imagem enviada."}, status=400)

    suffix = os.path.splitext(selfie.name)[1] or ".jpg"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        for chunk in selfie.chunks():
            tmp.write(chunk)
        caminho_tmp = tmp.name

    try:
        resultados = FaceSearchService.buscar_fotos_por_selfie(
            caminho_selfie=caminho_tmp,
            evento_id=evento.id,
        )
    except Exception:
        return JsonResponse(
            {"erro": "Não foi possível processar a imagem. Tente uma foto com seu rosto bem visível."},
            status=422,
        )
    finally:
        os.remove(caminho_tmp)

    if not resultados:
        return JsonResponse({"encontrado": False, "fotos": []})

    fotos_ids = [r.foto_id for r in resultados]
    fotos_por_id = {f.id: f for f in FotoEvento.objects.filter(id__in=fotos_ids)}

    payload = [
        {
            "foto_id": r.foto_id,
            "url": fotos_por_id[r.foto_id].imagem.url,
            "thumbnail_url": (
                fotos_por_id[r.foto_id].thumbnail.url
                if fotos_por_id[r.foto_id].thumbnail else None
            ),
            "similaridade": r.similaridade,
        }
        for r in resultados
    ]

    return JsonResponse({"encontrado": True, "total": len(payload), "fotos": payload})
