from django.db import models


class Country(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=3, unique=True)
    region = models.CharField(max_length=40)


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "Draft"
        SENT = "Sent"
        PAID = "Paid"

    number = models.CharField(max_length=20, unique=True)
    customer = models.CharField(max_length=100)
    date = models.DateField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)

    def __str__(self):
        return self.number


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.description