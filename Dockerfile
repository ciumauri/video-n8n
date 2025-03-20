# Base Python com imagem leve
FROM python:3.11.2-slim-bullseye

# Define o diretório de trabalho dentro do container
WORKDIR /code

# Instalar dependências do sistema necessárias para moviepy, ffmpeg e boto3
RUN apt-get update && apt-get install -y \
    gcc \
    libssl-dev \
    libffi-dev \
    musl-dev \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libx11-6 \
    ffmpeg \
    curl \
    imagemagick \
    && rm -rf /var/lib/apt/lists/*

# Copiar e instalar dependências do Python
COPY requirements.txt /code/requirements.txt

RUN python -m pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt && \
    pip freeze

# Garantir que boto3 esteja instalado
RUN pip install boto3

# Copiar a aplicação para dentro do container
COPY . .

# Garantir que a instalação do Gunicorn esteja presente
RUN pip install gunicorn flask

# Configurar variável de ambiente do Python
ENV PYTHONPATH=/code
ENV IMAGEMAGICK_BINARY=/usr/bin/convert

# Expor a porta usada pela aplicação
EXPOSE 5000

# Comando para iniciar o Gunicorn
CMD ["gunicorn", "-b", "0.0.0.0:5000", "app:app"]
