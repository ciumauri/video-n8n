# Verifica se usa 'docker compose' (CLI plugin) ou 'docker-compose' (standalone)
COMPOSE_CMD := $(shell if docker compose version > /dev/null 2>&1; then echo 'docker compose'; else echo 'docker-compose'; fi)

# Exibe os logs dos contêineres
logs:
	$(COMPOSE_CMD) -f docker-compose.yml logs

# Constrói as imagens Docker especificadas no docker-compose.yml
build:
	$(COMPOSE_CMD) -f docker-compose.yml build

# Inicia os contêineres com build e remove contêineres órfãos
start:
	$(COMPOSE_CMD) -f docker-compose.yml up --build --remove-orphans

# Inicia os contêineres com build no modo interativo (dev)
dev:
	$(COMPOSE_CMD) -f docker-compose.yml up

# Derruba os contêineres e remove a rede associada
down:
	$(COMPOSE_CMD) -f docker-compose.yml down

# Reinicia os contêineres (derruba e sobe novamente)
restart:
	$(COMPOSE_CMD) -f docker-compose.yml down
	$(COMPOSE_CMD) -f docker-compose.yml up --build --remove-orphans

# Exclui os volumes associados aos contêineres (limpeza completa)
clean:
	$(COMPOSE_CMD) -f docker-compose.yml down -v

# Mostra o status dos contêineres em execução
status:
	$(COMPOSE_CMD) -f docker-compose.yml ps

# Executa um shell bash no contêiner do n8n
bash-n8n:
	$(COMPOSE_CMD) -f docker-compose.yml exec n8n bash

# Executa um shell bash no contêiner do serviço Python
bash-video:
	$(COMPOSE_CMD) -f docker-compose.yml exec video-service bash

# Reinicia apenas o serviço Python
restart-video:
	$(COMPOSE_CMD) -f docker-compose.yml stop video-service
	$(COMPOSE_CMD) -f docker-compose.yml up --build -d video-service

# Reinicia apenas o n8n
restart-n8n:
	$(COMPOSE_CMD) -f docker-compose.yml stop n8n
	$(COMPOSE_CMD) -f docker-compose.yml up --build -d n8n
