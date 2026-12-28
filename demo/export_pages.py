import argparse
import os
from pathlib import Path

import django
from django.core.management import call_command
from django.http import HttpRequest
from django.template.loader import render_to_string
from django.test.utils import override_settings
from django.urls import get_script_prefix, resolve, reverse, set_script_prefix


PAGES = {
    "autocomplete-demo": "demo/autocomplete.html",
    "autocomplete-usage": "demo/usage.html",
    "autocomplete-implementation": "demo/implementation.html",
    "autocomplete-select-demo": "demo/autocomplete_select.html",
    "autocomplete-select-usage": "demo/select_usage.html",
    "autocomplete-select-implementation": "demo/select_implementation.html",
}


def export_pages(output, base_path):
    from rest_framework.renderers import JSONRenderer

    from .api import CountrySerializer, CountrySuggestions
    from .forms import CountryForm, CountrySelectForm

    base_path = "/" + base_path.strip("/") if base_path.strip("/") else ""
    sample_url = f"{base_path}/api/countries.json"
    sample_path = output / "api" / "countries.json"
    sample_path.parent.mkdir(parents=True, exist_ok=True)

    text_form = CountryForm()
    select_form = CountrySelectForm()
    forms = {"autocomplete-demo": text_form, "autocomplete-select-demo": select_form}
    text_widget = text_form.fields["country"].widget
    text_widget.api_url = sample_url
    text_widget.template_name = "demo/pages_widget.html"
    text_widget.attrs.update({
        ":aria-invalid": "requiredError ? 'true' : null",
        "aria-describedby": "ws-pages-form-error",
    })
    select_widget = select_form.fields["country"].widget
    select_widget.api_url = sample_url
    select_widget.template_name = "demo/pages_select_widget.html"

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
            for route, template in PAGES.items():
                request = HttpRequest()
                request.path = reverse(route)
                request.path_info = request.path.removeprefix(base_path)
                request.resolver_match = resolve(request.path_info)
                page_context = {"pages_export": True, "sample_url": sample_url}
                if route in forms:
                    page_context["form"] = forms[route]

                target = output / request.path_info.lstrip("/") / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(render_to_string(template, page_context, request=request), encoding="utf-8")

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
