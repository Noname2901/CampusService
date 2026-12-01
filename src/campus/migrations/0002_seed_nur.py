"""«Нұр» университетінің анықтамалықтарын жүктейді (campus/seed.py)."""
from django.db import migrations


def load(apps, schema_editor):
    from campus.seed import seed

    seed(
        apps.get_model("campus", "Building"),
        apps.get_model("campus", "Room"),
        apps.get_model("campus", "Workstation"),
        apps.get_model("campus", "Equipment"),
        apps.get_model("campus", "IssueCategory"),
    )


class Migration(migrations.Migration):
    dependencies = [("campus", "0001_initial")]

    operations = [migrations.RunPython(load, migrations.RunPython.noop)]
