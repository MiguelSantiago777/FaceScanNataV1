from django import forms

from .models import Evento


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            return [single_file_clean(d, initial) for d in data]
        return single_file_clean(data, initial)


class UploadEmLoteForm(forms.Form):
    evento = forms.ModelChoiceField(
        queryset=Evento.objects.all(),
        label="Evento",
    )
    fotos = MultipleFileField(
        label="Fotos individuais (selecione várias de uma vez)",
        required=False,
    )
    arquivo_zip = forms.FileField(
        label="OU envie um arquivo .zip com as fotos",
        required=False,
        help_text="O zip pode ter as fotos soltas ou dentro de subpastas — todas serão importadas.",
    )

    def clean(self):
        cleaned = super().clean()
        fotos = cleaned.get("fotos")
        arquivo_zip = cleaned.get("arquivo_zip")

        if not fotos and not arquivo_zip:
            raise forms.ValidationError(
                "Selecione fotos individuais ou envie um arquivo .zip."
            )

        if arquivo_zip and not arquivo_zip.name.lower().endswith(".zip"):
            raise forms.ValidationError("O arquivo enviado no campo zip precisa ter extensão .zip.")

        return cleaned
