from celery import Celery
from .config import settings

celery = Celery("intake", broker=settings.redis_url)
celery.conf.update(task_acks_late=True, task_reject_on_worker_lost=True)

@celery.task(name="process_case")
def process_case(case_id: str):
    print(f"Processing {case_id}") 