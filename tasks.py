from celery import Celery
from moviepy.editor import (
    ImageClip,
    VideoFileClip,
    AudioFileClip,
    concatenate_videoclips,
    vfx,
)
from PIL import Image
import requests
from io import BytesIO
import os
import time
import hashlib
from datetime import datetime
import uuid
import boto3
import logging

# Configuração do logger
logging.basicConfig(level=logging.DEBUG)

# Configuração do Celery
celery = Celery("tasks", broker="redis://redis:6379/0")

# Configuração do Amazon Polly
polly = boto3.client("polly", region_name="us-east-1")

# Configuração da pasta de saída dos vídeos
VIDEOS_FOLDER = "videos/"
os.makedirs(VIDEOS_FOLDER, exist_ok=True)
# Configuração da pasta de saída dos áudios
AUDIO_FOLDER = "audios/"
os.makedirs(AUDIO_FOLDER, exist_ok=True)
# Configuração da pasta de saída dos vídeos mesclados
MERGE_FOLDER = "merged_videos/"
os.makedirs(MERGE_FOLDER, exist_ok=True)

RESOLUTION_MAP = {
    "full-hd": (1920, 1080),
    "hd": (1280, 720),
    "sd": (640, 480),
}


def validate_position(position):
    """
    Valida e converte a posição em um formato padrão.
    """
    position_map = {
        "center-center": "center",
        "top-left": ("left", "top"),
        "top-right": ("right", "top"),
        "bottom-left": ("left", "bottom"),
        "bottom-right": ("right", "bottom"),
        "center-top": ("center", "top"),
        "center-bottom": ("center", "bottom"),
    }
    return position_map.get(position, "center")


def apply_zoom_effect(clip, zoom_factor, duration):
    """
    Aplica um efeito de zoom progressivo contínuo (zoom in) ao longo da duração do clipe.
    O zoom é configurado para ser extremamente lento e constante.
    """
    return clip.resize(
        lambda t: 1
        + (zoom_factor - 1) * (t / duration / 2)  # Zoom linear e muito lento
    )


def validar_json(config):
    MAX_DURATION = 300  # Limite máximo de duração em segundos
    MAX_SCENES = 10  # Limite máximo de cenas por grupo
    total_duration = 0

    for idx, group in enumerate(config):
        if "resolution" not in group or "scenes" not in group:
            raise ValueError(
                f"Grupo {idx + 1} está faltando campos obrigatórios ('resolution' ou 'scenes')."
            )
        if len(group["scenes"]) > MAX_SCENES:
            raise ValueError(
                f"Número máximo de cenas por grupo ({MAX_SCENES}) excedido no grupo {idx + 1}."
            )
        for scene in group["scenes"]:
            for element in scene.get("elements", []):
                if (
                    "type" not in element
                    or "src" not in element
                    or "position" not in element
                ):
                    raise ValueError(
                        f"Elemento no grupo {idx + 1} está faltando campos obrigatórios ('type', 'src' ou 'position')."
                    )
                total_duration += element.get("duration", 10)
                if total_duration > MAX_DURATION:
                    raise ValueError(
                        "Duração total dos vídeos excede o limite permitido de 300 segundos."
                    )


def json_to_video(config, output_file_base):
    fps = 25  # Taxa de quadros padrão
    output_files = []

    # Garantir que o diretório de saída exista
    if not os.path.exists(VIDEOS_FOLDER):
        os.makedirs(VIDEOS_FOLDER)

    for idx, group in enumerate(config):
        output_resolution = RESOLUTION_MAP.get(group["resolution"], (1920, 1080))
        all_clips = []  # Lista para armazenar todas as cenas do grupo

        # Processa cada cena do grupo
        for scene in group["scenes"]:
            scene_clips = []  # Lista para armazenar os clipes de cada cena

            for element in scene["elements"]:
                if element["type"] == "image":
                    try:
                        # Fazer download da imagem
                        response = requests.get(element["src"])
                        image_data = BytesIO(response.content)
                        img = Image.open(image_data).convert("RGBA")

                        # Salvar a imagem como arquivo temporário
                        image_hash = hashlib.md5(
                            element["src"].encode("utf-8")
                        ).hexdigest()
                        temp_image_path = f"temp_image_{image_hash}.png"
                        img.save(temp_image_path)

                        # Configurar o clipe de imagem
                        position = validate_position(element["position"])
                        zoom_factor = element.get("zoom", 2.00)  # Zoom padrão 1.02x
                        duration = element.get("duration", 10)

                        image_clip = (
                            ImageClip(temp_image_path)
                            .set_duration(duration)
                            .resize(output_resolution)
                            .set_position(position)
                        )

                        # Aplicar o efeito de zoom progressivo
                        image_clip = apply_zoom_effect(
                            image_clip, zoom_factor, duration
                        )

                        # Adicionar à lista de clipes da cena
                        scene_clips.append(image_clip)
                        os.remove(temp_image_path)  # Remover a imagem temporária
                    except Exception as e:
                        logging.error(
                            f"Erro ao processar a imagem {element['src']}: {e}"
                        )
                        raise

            if scene_clips:
                # Concatenar clipes de todas as imagens da cena
                final_scene_video = concatenate_videoclips(
                    scene_clips, method="compose"
                )
                all_clips.append(final_scene_video)

        if all_clips:
            # Concatenar todas as cenas do grupo
            final_video = concatenate_videoclips(all_clips, method="compose")
            timestamp = int(time.time())
            output_file_unique = os.path.join(
                VIDEOS_FOLDER, f"{output_file_base}_{idx + 1}_{timestamp}.mp4"
            )
            final_video.write_videofile(output_file_unique, fps=fps, codec="libx264")
            output_files.append(output_file_unique)

    return output_files


@celery.task(bind=True)
def generate_video_task(self, config):
    try:
        output_files = json_to_video(config, "output_video")
        # Atualiza explicitamente o estado para "SUCCESS"
        self.update_state(state="SUCCESS", meta={"output_files": output_files})
        return {"output_files": output_files}
    except Exception as e:
        self.update_state(state="FAILURE", meta={"error": str(e)})
        raise self.retry(exc=e)


@celery.task(bind=True)
def generate_audio_task(self, text):
    try:
        # Configurar a chamada ao Amazon Polly
        response = polly.synthesize_speech(
            Text=text,
            OutputFormat="mp3",
            VoiceId="Thiago",  # Voz masculina em Português Brasileiro
            LanguageCode="pt-BR",
            Engine="neural",
        )

        # Salva o arquivo de áudio gerado
        audio_file = os.path.join(
            AUDIO_FOLDER, f"audio_{datetime.utcnow().isoformat()}.mp3"
        )
        with open(audio_file, "wb") as file:
            file.write(response["AudioStream"].read())

        # Atualizar o estado do Celery
        self.update_state(state="SUCCESS", meta={"output_file": audio_file})
        return {"output_file": audio_file}

    except Exception as e:
        self.update_state(state="FAILURE", meta={"error": str(e)})
        raise self.retry(exc=e)


@celery.task(bind=True)
def merge_video_audio_task(self, config):
    try:
        output_files = []

        # Garantir que o diretório de saída exista
        if not os.path.exists(VIDEOS_FOLDER):
            os.makedirs(VIDEOS_FOLDER)

        for idx, item in enumerate(config):
            video_clips = []
            audio_clips = []

            # Processar vídeos
            for scene in item.get("scenes", []):
                for element in scene.get("elements", []):
                    if element["type"] == "video":
                        try:
                            video = VideoFileClip(element["src"])
                            video_clips.append(video)
                        except Exception as e:
                            logging.error(
                                f"Erro ao processar vídeo {element['src']}: {e}"
                            )
                            raise

            # Concatenar todos os vídeos (se houver mais de um)
            if video_clips:
                final_video = concatenate_videoclips(video_clips, method="compose")
            else:
                raise ValueError("Nenhum vídeo encontrado para processar.")

            # Processar áudios
            for element in item.get("elements", []):
                if element["type"] == "audio":
                    try:
                        audio = AudioFileClip(element["src"])
                        audio_clips.append(audio)
                    except Exception as e:
                        logging.error(f"Erro ao processar áudio {element['src']}: {e}")
                        raise

            # Ajustar vídeo à duração do áudio
            if audio_clips:
                final_audio = audio_clips[0]  # Usar o primeiro áudio
                audio_duration = final_audio.duration

                if final_video.duration != audio_duration:
                    # Ajustar a velocidade do vídeo para coincidir com o áudio
                    speed_factor = final_video.duration / audio_duration
                    final_video = final_video.fx(vfx.speedx, factor=speed_factor)

                # Mesclar o áudio ajustado ao vídeo
                final_video = final_video.set_audio(final_audio)

            # Gerar um identificador único para o arquivo
            unique_id = uuid.uuid4().hex
            output_file_unique = os.path.join(
                VIDEOS_FOLDER, f"merged_output_{idx + 1}_{unique_id}.mp4"
            )
            final_video.write_videofile(
                output_file_unique, fps=item.get("fps", 25), codec="libx264"
            )
            output_files.append(output_file_unique)

        # Atualizar o estado do Celery para "SUCCESS"
        self.update_state(state="SUCCESS", meta={"output_files": output_files})
        return {"output_files": output_files}

    except Exception as e:
        self.update_state(state="FAILURE", meta={"error": str(e)})
        raise self.retry(exc=e)
