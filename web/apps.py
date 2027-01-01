from django.apps import AppConfig


class WebConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'web'
    verbose_name = 'StudyArena web app'

    def ready(self):
        from . import pictures
        pictures.connect()
