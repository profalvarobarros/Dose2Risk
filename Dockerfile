# Multi-stage build
FROM python:3.9-slim AS builder
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt


# --- Imagem Final ---
FROM python:3.9-slim
WORKDIR /app

# Copiar libs instaladas para o local padrão do Python
COPY --from=builder /install /usr/local

# Copiar código fonte
COPY . .

# Criar usuário não-root
RUN useradd -m doseuser && chown -R doseuser /app
USER doseuser

EXPOSE 5000
ENV FLASK_APP=run.py
ENV FLASK_ENV=production

# Railway/Easypanel injetam a porta via variável $PORT em tempo de execução.
# Usa bash (não sh/dash) pois o dash interpreta os parênteses de create_app() como
# erro de sintaxe. As aspas simples ao redor do app string preservam os parênteses.
CMD ["bash", "-c", "gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 4 --timeout 300 'dose2risk.api:create_app()'"]
