from celery import Celery


def make_celery():
    """Configura o Celery com backend e broker usando Redis."""
    celery = Celery(
        __name__, backend="redis://redis:6379/0", broker="redis://redis:6379/0"
    )
    celery.conf.update(
        task_track_started=True,
        task_time_limit=600,  # Tempo máximo de execução (10 min)
    )
    return celery


celery = make_celery()
