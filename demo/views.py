from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse_lazy
from django.views.decorators.http import require_http_methods
from django.views.generic import CreateView, DeleteView, DetailView, UpdateView

from .api import CountrySerializer
from .forms import CountryDatatableForm, CountryForm, CountryRecordForm, CountrySelectForm
from .models import Country


@require_http_methods(["GET", "POST"])
def autocomplete_demo(request):
    form = CountryForm(request.POST if request.method == "POST" else None)
    submitted_value = form.cleaned_data["country"] if form.is_valid() else None
    return render(request, "demo/autocomplete.html", {"form": form, "submitted_value": submitted_value})


@require_http_methods(["GET", "POST"])
def autocomplete_select_demo(request, form_class=CountrySelectForm, template_name="demo/autocomplete_select.html"):
    form = form_class(request.POST if request.method == "POST" else None)
    submitted_country = form.cleaned_data["country"] if form.is_valid() else None
    return render(request, template_name, {"form": form, "submitted_country": submitted_country})


@require_http_methods(["GET"])
def datatable_demo(request):
    return render(request, "demo/datatable.html", {"form": CountryDatatableForm()})


class CountryDetails(DetailView):
    model = Country
    template_name = "demo/datatable_details.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["country_flag"] = CountrySerializer(self.object).data["flag_url"]
        return context


class CountrySidebar(CountryDetails):
    """The details as an HTML fragment for the datatable sidebar."""

    template_name = "demo/datatable_sidebar.html"


class CountryCreate(CreateView):
    model = Country
    form_class = CountryRecordForm
    template_name = "demo/datatable_record_form.html"
    success_url = reverse_lazy("datatable-demo")


class CountryEdit(UpdateView):
    model = Country
    form_class = CountryRecordForm
    template_name = "demo/datatable_record_form.html"
    success_url = reverse_lazy("datatable-demo")


class CountryDelete(DeleteView):
    model = Country
    template_name = "demo/datatable_delete.html"
    success_url = reverse_lazy("datatable-demo")


class SidebarSaveMixin:
    """Answer a sidebar or dialog form with 204 instead of a redirect, so the table reloads."""

    def form_valid(self, form):
        super().form_valid(form)
        return HttpResponse(status=204)


class CountryCreateDialog(SidebarSaveMixin, CountryCreate):
    template_name = "demo/datatable_edit_sidebar.html"


class CountryEditSidebar(SidebarSaveMixin, CountryEdit):
    template_name = "demo/datatable_edit_sidebar.html"


class CountryDeleteSidebar(SidebarSaveMixin, CountryDelete):
    template_name = "demo/datatable_delete_sidebar.html"
