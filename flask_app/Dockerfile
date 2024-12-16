# Derivar da imagem base
FROM python:3.11.2-slim-bullseye

WORKDIR /code

# Copiar código da aplicação Flask
COPY . .

# Configurar o PYTHONPATH
ENV PYTHONPATH=/code

# Configurar o comando de inicialização
CMD ["gunicorn", "-b", "0.0.0.0:5000", "app:app"]
