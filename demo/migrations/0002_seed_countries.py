from django.db import migrations


COUNTRIES = (
    ("Argentina", "ARG", "Americas"),
    ("Australia", "AUS", "Oceania"),
    ("Austria", "AUT", "Europe"),
    ("Belgium", "BEL", "Europe"),
    ("Brazil", "BRA", "Americas"),
    ("Canada", "CAN", "Americas"),
    ("Chile", "CHL", "Americas"),
    ("Costa Rica", "CRI", "Americas"),
    ("Denmark", "DNK", "Europe"),
    ("Egypt", "EGY", "Africa"),
    ("Finland", "FIN", "Europe"),
    ("France", "FRA", "Europe"),
    ("Germany", "DEU", "Europe"),
    ("Ghana", "GHA", "Africa"),
    ("Greece", "GRC", "Europe"),
    ("Iceland", "ISL", "Europe"),
    ("India", "IND", "Asia"),
    ("Indonesia", "IDN", "Asia"),
    ("Ireland", "IRL", "Europe"),
    ("Italy", "ITA", "Europe"),
    ("Japan", "JPN", "Asia"),
    ("Kenya", "KEN", "Africa"),
    ("Malaysia", "MYS", "Asia"),
    ("Mexico", "MEX", "Americas"),
    ("Morocco", "MAR", "Africa"),
    ("Netherlands", "NLD", "Europe"),
    ("New Zealand", "NZL", "Oceania"),
    ("Norway", "NOR", "Europe"),
    ("Peru", "PER", "Americas"),
    ("Portugal", "PRT", "Europe"),
    ("Singapore", "SGP", "Asia"),
    ("South Africa", "ZAF", "Africa"),
    ("South Korea", "KOR", "Asia"),
    ("Spain", "ESP", "Europe"),
    ("Sweden", "SWE", "Europe"),
    ("Thailand", "THA", "Asia"),
)


def seed_countries(apps, schema_editor):
    countries = apps.get_model("demo", "Country").objects.using(schema_editor.connection.alias)
    countries.bulk_create(
        countries.model(name=name, code=code, region=region)
        for name, code, region in COUNTRIES
    )


def remove_countries(apps, schema_editor):
    countries = apps.get_model("demo", "Country").objects.using(schema_editor.connection.alias)
    countries.filter(code__in=[code for _, code, _ in COUNTRIES]).delete()


class Migration(migrations.Migration):
    dependencies = [("demo", "0001_initial")]
    operations = [migrations.RunPython(seed_countries, remove_countries)]
