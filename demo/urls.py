from django.urls import path
from django.views.generic import TemplateView

from .api import CountrySuggestionDetail, CountrySuggestions
from .views import autocomplete_demo, autocomplete_select_demo


urlpatterns = [
    path("", autocomplete_demo, name="autocomplete-demo"),
    path("docs/usage/", TemplateView.as_view(template_name="demo/usage.html"), name="autocomplete-usage"),
    path("docs/implementation/", TemplateView.as_view(template_name="demo/implementation.html"), name="autocomplete-implementation"),
    path("select/", autocomplete_select_demo, name="autocomplete-select-demo"),
    path("select/docs/usage/", TemplateView.as_view(template_name="demo/select_usage.html"), name="autocomplete-select-usage"),
    path("select/docs/implementation/", TemplateView.as_view(template_name="demo/select_implementation.html"), name="autocomplete-select-implementation"),
    path("api/countries/", CountrySuggestions.as_view(), name="country-suggestions"),
    path("api/countries/<int:pk>/", CountrySuggestionDetail.as_view(), name="country-suggestion-detail"),
]
