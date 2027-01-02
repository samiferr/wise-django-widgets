import re

from django import forms
from django.urls import reverse_lazy

from wise_django_widgets.widgets import WSAutocompleteInput, WSAutocompleteSelect, WSAutocompleteTableSelect, WSDatatable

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


def _country_choice(widget_class, **widget_options):
    countries = Country.objects.all()
    return forms.ModelChoiceField(
        label="Country",
        queryset=countries,
        widget=widget_class(
            api_url=reverse_lazy("country-suggestions"),
            page_size=8,
            placeholder="Search for a country",
            queryset=countries,
            **widget_options,
        ),
    )


class CountrySelectForm(forms.Form):
    country = _country_choice(WSAutocompleteSelect)


class CountryTableSelectForm(forms.Form):
    country = _country_choice(
        WSAutocompleteTableSelect,
        columns=[("label", "Country"), ("code", "ISO code"), ("region", "Region")],
    )


def _country_row_filters():
    return [
        {
            "key": "region",
            "label": "Region",
            "type": "select",
            "choices": Country.objects.order_by("region").values_list("region", flat=True).distinct().iterator(),
            "multiple": True,
        },
        {"key": "code", "label": "ISO code contains", "type": "text", "placeholder": "For example, JP"},
    ]


class CountryDatatableForm(forms.Form):
    country = forms.CharField(
        required=False,
        widget=WSDatatable(
            api_url=reverse_lazy("country-rows"),
            page_size=20,
            placeholder="Search countries and territories",
            columns=[
                {"key": "id", "label": "ID", "format": "id"},
                ("name", "Country"),
                {"key": "code", "label": "ISO code", "format": "code"},
                ("region", "Region"),
            ],
            ordering="-id",
            filters=_country_row_filters,
            detail_url=reverse_lazy("datatable-country-details", args=[0]),
            edit_url=reverse_lazy("datatable-country-edit", args=[0]),
            delete_url=reverse_lazy("datatable-country-delete", args=[0]),
            detail_sidebar_url=reverse_lazy("datatable-country-sidebar", args=[0]),
            detail_title="Country details",
            edit_sidebar_url=reverse_lazy("datatable-country-edit-sidebar", args=[0]),
            edit_title="Edit country",
            delete_sidebar_url=reverse_lazy("datatable-country-delete-sidebar", args=[0]),
            delete_title="Delete country",
            create_url=reverse_lazy("datatable-country-create"),
            create_dialog_url=reverse_lazy("datatable-country-create-dialog"),
            create_title="Add country",
            create_label="Add country",
            created_message="Country added",
        ),
    )


class CountryRecordForm(forms.ModelForm):
    class Meta:
        model = Country
        fields = ("name", "code", "region")
        labels = {"code": "ISO code"}
        help_texts = {"code": "e.g. JPN", "region": "Pick one or type it"}
        widgets = {
            "name": forms.TextInput(attrs={"autofocus": True, "autocomplete": "off"}),
            "code": forms.TextInput(attrs={"class": "ws-demo-code-input", "autocomplete": "off", "spellcheck": "false"}),
            "region": forms.TextInput(attrs={"list": "country-regions", "autocomplete": "off"}),
        }

    def regions(self):
        return Country.objects.order_by("region").values_list("region", flat=True).distinct()

    def clean_code(self):
        code = self.cleaned_data["code"].upper()
        if not re.fullmatch(r"[A-Z]{3}", code):
            raise forms.ValidationError("Enter a three-letter country code.")
        return code
