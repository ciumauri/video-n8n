from flask import Flask, request, jsonify
from celery import Celery
from celery.result import AsyncResult
from celery_worker.app.tasks import (
    generate_video_task,
    merge_video_audio_task,
    validar_json,
)
import os
from datetime import datetime

app = Flask(__name__)

# Configuração da pasta de saída dos vídeos
OUTPUT_FOLDER = "videos/"
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# Configuração do Celery
app.config["CELERY_BROKER_URL"] = "redis://redis:6379/0"
app.config["CELERY_RESULT_BACKEND"] = "redis://redis:6379/0"


celery = Celery(app.name, broker=app.config["CELERY_BROKER_URL"])
celery.conf.update(app.config)


@app.route("/")
def index():
    return "Processo inicializado, e funcionando!"


@app.route("/start-task", methods=["POST"])
def start_task():
    try:
        config = request.get_json()
        if not config:
            return (
                jsonify(
                    [
                        {
                            "success": False,
                            "project": None,
                            "timestamp": datetime.utcnow().isoformat() + "Z",
                            "message": "JSON inválido ou ausente",
                        }
                    ]
                ),
                400,
            )

        # Validar JSON recebido
        validar_json(config)

        # Iniciar a tarefa assíncrona
        task = generate_video_task.delay(config)
        return (
            jsonify(
                [
                    {
                        "success": True,
                        "project": task.id,
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                    }
                ]
            ),
            202,
        )

    except ValueError as ve:
        return (
            jsonify(
                [
                    {
                        "success": False,
                        "project": None,
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "message": str(ve),
                    }
                ]
            ),
            400,
        )
    except Exception as e:
        return (
            jsonify(
                [
                    {
                        "success": False,
                        "project": None,
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "message": str(e),
                    }
                ]
            ),
            500,
        )


@app.route("/merge-video-audio", methods=["POST"])
def merge_video_audio():
    try:
        config = request.get_json()
        if not config:
            return (
                jsonify(
                    [
                        {
                            "success": False,
                            "project": None,
                            "timestamp": datetime.utcnow().isoformat() + "Z",
                            "message": "JSON inválido ou ausente",
                        }
                    ]
                ),
                400,
            )

        # Iniciar a tarefa assíncrona para mesclar vídeo e áudio
        task = merge_video_audio_task.delay(config)
        return (
            jsonify(
                [
                    {
                        "success": True,
                        "project": task.id,
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                    }
                ]
            ),
            202,
        )
    except Exception as e:
        return (
            jsonify(
                [
                    {
                        "success": False,
                        "project": None,
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "message": str(e),
                    }
                ]
            ),
            500,
        )


@app.route("/check-status/<task_id>", methods=["GET"])
def check_status(task_id):
    try:
        # Busca o status da tarefa
        task = AsyncResult(task_id)

        # Verifica se o task_id é válido
        if not task:
            return (
                jsonify(
                    [
                        {
                            "success": False,
                            "project": task_id,
                            "timestamp": datetime.utcnow().isoformat() + "Z",
                            "message": "Tarefa não encontrada.",
                        }
                    ]
                ),
                404,
            )

        # Recupera o estado e metadados
        state = task.state
        meta = task.result if state == "SUCCESS" else task.info

        # Mapeamento do estado da tarefa
        state_map = {
            "PENDING": {"success": False, "message": "Tarefa pendentesssss."},
            "SUCCESS": {
                "success": True,
                "message": "Tarefa concluída.",
                "result": meta,
            },
            "FAILURE": {"success": False, "message": f"Erro: {meta}"},
        }

        # Obter resposta com base no estado
        state_response = state_map.get(
            state, {"success": False, "message": f"Estado desconhecido: {state}"}
        )

        # Adicionar informações adicionais à resposta
        state_response.update(
            {"project": task_id, "timestamp": datetime.utcnow().isoformat() + "Z"}
        )

        return jsonify([state_response]), 200

    except Exception as e:
        return (
            jsonify(
                [
                    {
                        "success": False,
                        "project": task_id,
                        "timestamp": datetime.utcnow().isoformat() + "Z",
                        "message": f"Erro interno: {str(e)}",
                    }
                ]
            ),
            500,
        )
