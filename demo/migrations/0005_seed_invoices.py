import datetime
from decimal import Decimal

from django.db import migrations


CUSTOMERS = (
    "Atlas Bakery", "Blue Harbour Studio", "Cedar Clinic", "Delta Logistics",
    "Elm Street Books", "Fjord Coffee", "Granite Builders", "Helio Energy",
)

ITEMS = (
    ("Design workshop", "450.00"), ("Development day", "620.00"), ("Hosting, one month", "35.00"),
    ("Support plan", "120.00"), ("Training session", "280.00"), ("Domain renewal", "18.50"),
    ("Code review", "310.00"), ("Accessibility audit", "540.00"),
)


def seed_invoices(apps, schema_editor):
    alias = schema_editor.connection.alias
    invoices = apps.get_model("demo", "Invoice").objects.using(alias)
    lines = apps.get_model("demo", "InvoiceLine").objects.using(alias)
    for index in range(30):
        invoice = invoices.create(
            number=f"INV-{1001 + index}",
            customer=CUSTOMERS[index % len(CUSTOMERS)],
            date=datetime.date(2026, 1, 5) + datetime.timedelta(days=index * 11),
            status=("Paid", "Paid", "Sent", "Draft")[index % 4],
        )
        for offset in range(2 + index % 4):
            description, price = ITEMS[(index + offset * 3) % len(ITEMS)]
            lines.create(
                invoice=invoice, description=description,
                quantity=1 + (index + offset) % 5, unit_price=Decimal(price),
            )


def remove_invoices(apps, schema_editor):
    invoices = apps.get_model("demo", "Invoice").objects.using(schema_editor.connection.alias)
    invoices.filter(number__in=[f"INV-{1001 + index}" for index in range(30)]).delete()


class Migration(migrations.Migration):
    dependencies = [("demo", "0004_invoices")]
    operations = [migrations.RunPython(seed_invoices, remove_invoices)]
