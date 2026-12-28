from django import forms
from django.urls import reverse_lazy

from wise_django_widgets.widgets import WSAutocompleteInput, WSAutocompleteSelect

from .models import Country


class CountryForm(forms.Form):
    country = forms.CharField(
        label="Country or custom value",
        max_length=100,
        widget=WSAutocompleteInput(
            api_url=reverse_lazy("country-suggestions"),
            page_size=8,
            placeholder="Try Japan or enter a value",
        ),
    )


class CountrySelectForm(forms.Form):
    country = forms.ModelChoiceField(
        label="Country",
        queryset=Country.objects.all(),
        widget=WSAutocompleteSelect(
            api_url=reverse_lazy("country-suggestions"),
            page_size=8,
            placeholder="Search for a country",
            queryset=Country.objects.all(),
        ),
    )
