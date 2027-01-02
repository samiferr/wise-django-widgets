from django.db.models import Count
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from wise_django_widgets.navigation import NavigationMixin
from wise_django_widgets.tabs import Tab, Tabs

from .api import CountrySerializer
from .forms import CountryDatatableForm, CountryForm, CountryRecordForm, CountrySelectForm
from .models import Country
from .navigation import example_navigation, navigation as demo_navigation


class FormDemoView(NavigationMixin, TemplateView):
    navigation = demo_navigation
    form_class = None

    def post(self, request, *args, **kwargs):
        return self.get(request, *args, **kwargs)

    def get_form(self):
        return self.form_class(self.request.POST if self.request.method == "POST" else None)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = self.get_form()
        context["form"] = form
        if form.is_valid():
            context[self.submitted_context_name] = form.cleaned_data["country"]
        return context


class AutocompleteDemo(FormDemoView):
    template_name = "demo/autocomplete.html"
    form_class = CountryForm
    submitted_context_name = "submitted_value"


class AutocompleteSelectDemo(FormDemoView):
    template_name = "demo/autocomplete_select.html"
    form_class = CountrySelectForm
    submitted_context_name = "submitted_country"


class DatatableDemo(NavigationMixin, TemplateView):
    template_name = "demo/datatable.html"
    navigation = demo_navigation

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = CountryDatatableForm()
        return context


class DemoTemplateView(NavigationMixin, TemplateView):
    navigation = demo_navigation


class NavigationDemoView(DemoTemplateView):
    template_name = "demo/navigation.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["example_navigation"] = example_navigation.resolve(self.request)
        return context


def demo_tabs():
    return Tabs(
        [
            Tab("Overview", url_name="tabs-overview"),
            Tab("Regions", url_name="tabs-regions"),
            Tab("Countries", url_name="tabs-countries"),
        ],
        name="country-tabs",
        label="Country data",
    )


class TabsDemoView(DemoTemplateView):
    template_name = "demo/tabs.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["tabs"] = demo_tabs()
        return context


class TabsOverview(TemplateView):
    """An HTML fragment for one tab, as are the two views below."""

    template_name = "demo/tabs_overview.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["country_count"] = Country.objects.count()
        context["region_count"] = Country.objects.values("region").distinct().count()
        return context


class TabsRegions(TemplateView):
    template_name = "demo/tabs_regions.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["regions"] = Country.objects.values("region").annotate(total=Count("id")).order_by("region")
        return context


class TabsCountries(ListView):
    template_name = "demo/tabs_countries.html"
    context_object_name = "countries"
    queryset = Country.objects.order_by("name")[:10]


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

    def form_valid(self, form):
        response = super().form_valid(form)
        response["X-Record-Id"] = self.object.pk
        return response


class CountryEditSidebar(SidebarSaveMixin, CountryEdit):
    template_name = "demo/datatable_edit_sidebar.html"


class CountryDeleteSidebar(SidebarSaveMixin, CountryDelete):
    template_name = "demo/datatable_delete_sidebar.html"
