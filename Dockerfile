FROM python:3.11.2-slim-bullseye

WORKDIR /code

# Instalar dependências do sistema necessárias para moviepy, ffmpeg e outros pacotes
RUN apt-get update && apt-get install -y \
    gcc \
    libssl-dev \
    libffi-dev \
    musl-dev \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libx11-6 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Copiar e instalar dependências do Python
COPY requirements.txt /code/requirements.txt

RUN python -m pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip freeze

# Copiar a aplicação Flask
COPY . .

# Garantir que a instalação do Gunicorn esteja presente
RUN pip install gunicorn flask

# Definir PYTHONPATH para o diretório raiz
ENV PYTHONPATH=/code

# Iniciar o Gunicorn
CMD ["gunicorn", "-b", "0.0.0.0:5000", "app:app"]
