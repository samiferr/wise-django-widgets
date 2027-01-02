import argparse
import os
from pathlib import Path

import django
from django.core.management import call_command
from django.http import HttpRequest
from django.template.loader import render_to_string
from django.test import RequestFactory
from django.test.utils import override_settings
from django.urls import get_script_prefix, resolve, reverse, set_script_prefix

from .navigation import example_navigation, navigation


PAGES = {
    "autocomplete-demo": "demo/autocomplete.html",
    "autocomplete-usage": "demo/usage.html",
    "autocomplete-implementation": "demo/implementation.html",
    "autocomplete-select-demo": "demo/autocomplete_select.html",
    "autocomplete-select-usage": "demo/select_usage.html",
    "autocomplete-select-implementation": "demo/select_implementation.html",
    "autocomplete-table-select-demo": "demo/autocomplete_table_select.html",
    "autocomplete-table-select-usage": "demo/table_select_usage.html",
    "autocomplete-table-select-implementation": "demo/table_select_implementation.html",
    "datatable-demo": "demo/datatable.html",
    "datatable-usage": "demo/datatable_usage.html",
    "datatable-implementation": "demo/datatable_implementation.html",
    "simple-data-page": "demo/simple_data_page.html",
    "navigation-demo": "demo/navigation.html",
    "navigation-usage": "demo/navigation_usage.html",
    "navigation-implementation": "demo/navigation_implementation.html",
    "tabs-demo": "demo/tabs.html",
    "tabs-usage": "demo/tabs_usage.html",
}


def render_page(output, base_path, route, template, context, args=None):
    request = HttpRequest()
    request.path = reverse(route, args=args)
    request.path_info = request.path.removeprefix(base_path)
    request.resolver_match = resolve(request.path_info)
    target = output / request.path_info.lstrip("/") / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    page_context = {**context, "navigation": navigation.resolve(request)}
    if route == "navigation-demo":
        page_context["example_navigation"] = example_navigation.resolve(request)
    target.write_text(render_to_string(template, page_context, request=request), encoding="utf-8")


def export_pages(output, base_path):
    from rest_framework.renderers import JSONRenderer

    from .api import CountrySerializer, CountrySuggestions
    from .forms import CountryDatatableForm, CountryForm, CountryRecordForm, CountrySelectForm, CountryTableSelectForm
    from .views import TabsCountries, TabsOverview, TabsRegions, demo_tabs

    base_path = "/" + base_path.strip("/") if base_path.strip("/") else ""
    sample_url = f"{base_path}/api/countries.json"
    sample_path = output / "api" / "countries.json"
    sample_path.parent.mkdir(parents=True, exist_ok=True)

    form_configs = {
        "autocomplete-demo": (CountryForm, "demo/pages_widget.html"),
        "autocomplete-select-demo": (CountrySelectForm, "demo/pages_select_widget.html"),
        "autocomplete-table-select-demo": (CountryTableSelectForm, "demo/pages_table_select_widget.html"),
        "datatable-demo": (CountryDatatableForm, "demo/pages_datatable_widget.html"),
        "simple-data-page": (CountryDatatableForm, "demo/pages_datatable_widget.html"),
    }
    forms = {}
    for route, (form_class, widget_template) in form_configs.items():
        form = form_class()
        widget = form.fields["country"].widget
        widget.api_url = sample_url
        widget.template_name = widget_template
        forms[route] = form

    forms["autocomplete-demo"].fields["country"].widget.attrs.update({
        ":aria-invalid": "requiredError ? 'true' : null",
        "aria-describedby": "ws-pages-form-error",
    })
    for route in ("datatable-demo", "simple-data-page"):
        datatable = forms[route].fields["country"].widget
        datatable.edit_url = None
        datatable.delete_url = None
        datatable.create_url = None

    previous_prefix = get_script_prefix()
    try:
        set_script_prefix(base_path + "/")
        with override_settings(STATIC_URL=f"{base_path}/static/", STATIC_ROOT=output / "static"):
            rows = CountrySerializer(CountrySuggestions.queryset.all(), many=True).data
            sample_path.write_bytes(JSONRenderer().render({
                "count": len(rows),
                "next": None,
                "previous": None,
                "results": rows,
            }))
            context = {"pages_export": True, "sample_url": sample_url}
            for route, template in PAGES.items():
                page = {**context, "form": forms.get(route)}
                if route == "tabs-demo":
                    page["tabs"] = demo_tabs()
                render_page(output, base_path, route, template, page)

            for view, route in ((TabsOverview, "tabs-overview"), (TabsRegions, "tabs-regions"), (TabsCountries, "tabs-countries")):
                request = RequestFactory().get(reverse(route))
                target = output / reverse(route).removeprefix(base_path).lstrip("/") / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(view.as_view()(request).render().content)

            render_page(output, base_path, "datatable-country-create-dialog", "demo/datatable_edit_sidebar.html",
                        {**context, "form": CountryRecordForm()})

            record_pages = {
                "datatable-country-details": "demo/datatable_details.html",
                "datatable-country-sidebar": "demo/datatable_sidebar.html",
                "datatable-country-edit-sidebar": "demo/datatable_edit_sidebar.html",
                "datatable-country-delete-sidebar": "demo/datatable_delete_sidebar.html",
            }
            for row in rows:
                record = {**context, "country": row, "country_flag": row["flag_url"]}
                record["form"] = CountryRecordForm(initial=row)
                for route, template in record_pages.items():
                    render_page(output, base_path, route, template, record, args=[row["id"]])

            call_command("collectstatic", interactive=False, ignore=["rest_framework"], verbosity=0)
    finally:
        set_script_prefix(previous_prefix)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export the demo and its guides for GitHub Pages.")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--base-path", default="", help="URL prefix, such as /wise-django-widgets")
    args = parser.parse_args()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "demo.settings")
    django.setup()
    export_pages(args.output.resolve(), args.base_path)
