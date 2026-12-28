import csv
from pathlib import Path

from django.db import migrations


def seed_world_countries(apps, schema_editor):
    Country = apps.get_model("demo", "Country")
    countries = Country.objects.using(schema_editor.connection.alias)
    existing_codes = set(countries.values_list("code", flat=True))
    with Path(__file__).with_name("countries.csv").open(encoding="utf-8", newline="") as source:
        countries.bulk_create(
            Country(**row) for row in csv.DictReader(source) if row["code"] not in existing_codes
        )


class Migration(migrations.Migration):
    dependencies = [("demo", "0002_seed_countries")]
    # Keep existing country records when rolling back the seed migration.
    operations = [migrations.RunPython(seed_world_countries, migrations.RunPython.noop)]
