# Galeria de Eventos com Reconhecimento Facial (DeepFace + Django)

## Pré-requisitos
- Python 3.9 a 3.11 (NÃO usar 3.12+, o TensorFlow/DeepFace ainda não suporta bem)

## Passo a passo

### 1. Criar e ativar o ambiente virtual
```bash
cd galeria_eventos
python3 -m venv venv

# Ativar:
source venv/bin/activate          # Linux/Mac
venv\Scripts\activate             # Windows
```

### 2. Instalar dependências
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configurar variáveis de ambiente (opcional)
Copie `.env.example` para `.env` e ajuste se for usar Postgres.

### 4. Rodar migrações
```bash
python manage.py makemigrations galeria
python manage.py migrate
```

### 5. Criar superusuário (Admin)
```bash
python manage.py createsuperuser
```

### 6. Aquecer o modelo DeepFace (baixa os pesos do Facenet ~90MB)
```bash
python -c "from deepface import DeepFace; DeepFace.build_model('Facenet')"
```

### 7. Rodar o servidor
```bash
python manage.py runserver
```

### 8. Testar o fluxo
1. Acesse http://127.0.0.1:8000/admin/ e faça login.
2. Crie um **Evento** (nome, data, slug).
3. Crie uma **FotoEvento** vinculada ao evento e faça upload de uma foto com rosto.
   → A indexação (DeepFace) roda automaticamente ao salvar.
4. Confira se `status_indexacao` virou **CONCLUIDO**.
5. Acesse http://127.0.0.1:8000/galeria/evento/<slug-do-evento>/
6. Clique em "Procurar Minhas Fotos", envie uma selfie e veja o resultado.

## Problemas comuns
- `ModuleNotFoundError: tensorflow` → confirme que `tf-keras` foi instalado e que a versão do Python é ≤3.11.
- Primeiro upload muito lento → normal, é o download do modelo (Passo 6 evita isso).
- Erro na selfie ("nenhum rosto detectado") → oriente o visitante a tirar foto de frente, com boa iluminação.

## CSS de produção (Tailwind via npm/PostCSS)
Por padrão o template já referencia `static/dist/output.css` (não usa mais CDN).
Antes de rodar pela primeira vez, gere esse CSS — veja o passo a passo completo
em **`TAILWIND_SETUP.md`**. Resumo:
```bash
npm install
npm run build:css
```

## Produção (Postgres + pgvector) — opcional
1. `CREATE EXTENSION IF NOT EXISTS vector;` no Postgres.
2. `pip install pgvector django-pgvector`
3. Trocar `DATABASES` em `core/settings.py` (ver comentário no arquivo).
4. Trocar `embedding = models.JSONField()` por `VectorField(dimensions=128)` em `galeria/models.py`.
5. `python manage.py makemigrations && python manage.py migrate`
