# Tailwind CSS em produção — via npm/PostCSS

Este projeto já está pronto para usar o Tailwind compilado localmente,
em vez do CDN (`cdn.tailwindcss.com`, que só serve para prototipagem).

Arquivos já configurados:
- `package.json` → dependências e scripts de build
- `postcss.config.js` → pipeline PostCSS (tailwindcss + autoprefixer)
- `tailwind.config.js` → aponta para os templates do app `galeria`
- `static/src/input.css` → arquivo fonte com as diretivas `@tailwind`
- `static/dist/output.css` → onde o CSS final é gerado (placeholder por enquanto)
- `galeria/templates/galeria/galeria.html` → já referencia `{% static 'dist/output.css' %}`

## Passo 1 — Instalar dependências Node

Requer Node.js 18+ instalado.

```bash
npm install
```

## Passo 2 — Gerar o CSS de produção (minificado)

```bash
npm run build:css
```

Isso roda o Tailwind e substitui `static/dist/output.css` pelo CSS real,
contendo só as classes usadas nos templates, já minificado.

## Passo 3 — Modo desenvolvimento (opcional)

Enquanto estiver editando o HTML/Tailwind, rode em modo watch (regenera
o CSS automaticamente a cada alteração):

```bash
npm run watch:css
```

Deixe esse comando rodando em um terminal separado do
`python manage.py runserver`.

## Passo 4 — Coletar estáticos para deploy

Antes de subir para produção (com `DEBUG=False`), rode:

```bash
python manage.py collectstatic
```

Isso copia `static/dist/output.css` (e outros arquivos estáticos) para a
pasta `STATIC_ROOT` (`staticfiles/`), que deve ser servida pelo seu
servidor web (Nginx, Whitenoise, etc).

## Resumo do fluxo

```
npm install  →  npm run build:css  →  static/dist/output.css  →  collectstatic  →  staticfiles/
```

O template já está pronto (`{% static 'dist/output.css' %}`), então
depois do Passo 2 a página vai carregar o CSS local, sem depender do
CDN e sem o aviso `cdn.tailwindcss.com should not be used in production`.
