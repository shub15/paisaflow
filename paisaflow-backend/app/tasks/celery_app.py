"""
Celery application configuration for background tasks.
"""
from celery import Celery
from celery.schedules import crontab
from ..config import get_settings

settings = get_settings()

# Initialize Celery
celery_app = Celery(
    'paisaflow',
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=['app.tasks.agent_triggers', 'app.tasks.model_retrain', 'app.tasks.sms_tasks']
)

# Celery configuration
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Asia/Kolkata',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
)

# Periodic task schedule
celery_app.conf.beat_schedule = {
    'run-agents-every-6-hours': {
        'task': 'app.tasks.agent_triggers.run_all_agents',
        'schedule': settings.AGENT_CHECK_INTERVAL_HOURS * 3600,
    },
    'update-budget-tiers-daily': {
        'task': 'app.tasks.agent_triggers.update_budget_tiers',
        'schedule': crontab(hour=0, minute=0),  # Daily at midnight
    },
    'calculate-reserve-targets-weekly': {
        'task': 'app.tasks.agent_triggers.calculate_reserve_targets',
        'schedule': crontab(hour=1, minute=0, day_of_week=0),  # Sunday 1 AM
    },
    'retrain-model-weekly': {
        'task': 'app.tasks.model_retrain.retrain_lstm_model',
        'schedule': crontab(hour=2, minute=0, day_of_week=0),  # Sunday 2 AM
    },
}
