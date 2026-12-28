from django.shortcuts import render
from django.views.decorators.http import require_http_methods

from .forms import CountryForm, CountrySelectForm


@require_http_methods(["GET", "POST"])
def autocomplete_demo(request):
    form = CountryForm(request.POST if request.method == "POST" else None)
    submitted_value = form.cleaned_data["country"] if form.is_valid() else None
    return render(request, "demo/autocomplete.html", {"form": form, "submitted_value": submitted_value})


@require_http_methods(["GET", "POST"])
def autocomplete_select_demo(request):
    form = CountrySelectForm(request.POST if request.method == "POST" else None)
    submitted_country = form.cleaned_data["country"] if form.is_valid() else None
    return render(request, "demo/autocomplete_select.html", {"form": form, "submitted_country": submitted_country})
