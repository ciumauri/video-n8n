FROM python:3.11.2-slim-bullseye

WORKDIR /code

# Instalar dependências do sistema
RUN apt-get update && apt-get install -y \
    gcc libssl-dev libffi-dev musl-dev \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Copiar e instalar dependências Python
COPY requirements.txt /code/
RUN pip install --no-cache-dir -r requirements.txt

# Copiar código do Worker
COPY . .

# Comando para iniciar o Celery
CMD ["celery", "-A", "app.celery_app", "worker", "--loglevel=info"]
