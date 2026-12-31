from django.urls import path
from django.views.generic import TemplateView

from .api import CountryRows, CountrySuggestionDetail, CountrySuggestions
from .forms import CountryTableSelectForm
from .views import CountryCreate, CountryCreateDialog, CountryDelete, CountryDeleteSidebar, CountryDetails, CountryEdit, CountryEditSidebar, CountrySidebar, autocomplete_demo, autocomplete_select_demo, datatable_demo


urlpatterns = [
    path("", autocomplete_demo, name="autocomplete-demo"),
    path("docs/usage/", TemplateView.as_view(template_name="demo/usage.html"), name="autocomplete-usage"),
    path("docs/implementation/", TemplateView.as_view(template_name="demo/implementation.html"), name="autocomplete-implementation"),
    path("select/", autocomplete_select_demo, name="autocomplete-select-demo"),
    path("select/docs/usage/", TemplateView.as_view(template_name="demo/select_usage.html"), name="autocomplete-select-usage"),
    path("select/docs/implementation/", TemplateView.as_view(template_name="demo/select_implementation.html"), name="autocomplete-select-implementation"),
    path(
        "table-select/",
        autocomplete_select_demo,
        {"form_class": CountryTableSelectForm, "template_name": "demo/autocomplete_table_select.html"},
        name="autocomplete-table-select-demo",
    ),
    path(
        "table-select/docs/usage/",
        TemplateView.as_view(template_name="demo/table_select_usage.html"),
        name="autocomplete-table-select-usage",
    ),
    path(
        "table-select/docs/implementation/",
        TemplateView.as_view(template_name="demo/table_select_implementation.html"),
        name="autocomplete-table-select-implementation",
    ),
    path("api/countries/", CountrySuggestions.as_view(), name="country-suggestions"),
    path("api/countries/<int:pk>/", CountrySuggestionDetail.as_view(), name="country-suggestion-detail"),
    path("datatable/", datatable_demo, name="datatable-demo"),
    path("datatable/docs/usage/", TemplateView.as_view(template_name="demo/datatable_usage.html"), name="datatable-usage"),
    path("datatable/docs/implementation/", TemplateView.as_view(template_name="demo/datatable_implementation.html"), name="datatable-implementation"),
    path("datatable/countries/create/", CountryCreate.as_view(), name="datatable-country-create"),
    path("datatable/countries/create/dialog/", CountryCreateDialog.as_view(), name="datatable-country-create-dialog"),
    path("datatable/countries/<int:pk>/", CountryDetails.as_view(), name="datatable-country-details"),
    path("datatable/countries/<int:pk>/sidebar/", CountrySidebar.as_view(), name="datatable-country-sidebar"),
    path("datatable/countries/<int:pk>/edit/", CountryEdit.as_view(), name="datatable-country-edit"),
    path("datatable/countries/<int:pk>/edit/sidebar/", CountryEditSidebar.as_view(), name="datatable-country-edit-sidebar"),
    path("datatable/countries/<int:pk>/delete/sidebar/", CountryDeleteSidebar.as_view(), name="datatable-country-delete-sidebar"),
    path("datatable/countries/<int:pk>/delete/", CountryDelete.as_view(), name="datatable-country-delete"),
    path("api/datatable/countries/", CountryRows.as_view(), name="country-rows"),
]
