from django.apps import AppConfig
from django.db.backends.signals import connection_created
from django.dispatch import receiver


class MainappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'mainapp'


@receiver(connection_created)
def allow_parallel_test_reads(sender, connection, **kwargs) -> None:
    """Expose TestCase data to LangGraph worker threads on shared-cache SQLite."""
    database_name = str(connection.settings_dict.get("NAME", ""))
    if connection.vendor != "sqlite" or not database_name.startswith(
        "file:memorydb_"
    ):
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA read_uncommitted=ON")
