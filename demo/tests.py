import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from django.forms import CharField, Form
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from wise_django_widgets.widgets import WSAutocompleteInput, WSAutocompleteSelect

from .export_pages import export_pages
from .forms import CountrySelectForm
from .models import Country


class WidgetTests(SimpleTestCase):
    def test_render_preserves_django_attributes_and_bound_text(self):
        class SearchForm(Form):
            query = CharField(
                max_length=40,
                widget=WSAutocompleteInput(api_url="/api/countries/?region=Europe", attrs={"class": "custom"}),
            )

        form = SearchForm({"example-query": 'A "quoted" value'}, prefix="example")
        html = str(form["query"])

        self.assertIn('name="example-query"', html)
        self.assertIn('id="id_example-query"', html)
        self.assertIn('value="A &quot;quoted&quot; value"', html)
        self.assertIn('class="ws-autocomplete__input ws-autocomplete-input__input custom"', html)
        self.assertIn('maxlength="40"', html)
        self.assertIn(' required', html)
        self.assertIn('data-api-url="/api/countries/?region=Europe"', html)
        self.assertEqual(form["query"].value(), 'A "quoted" value')

    def test_both_widgets_share_media_in_dependency_order(self):
        class MixedForm(Form):
            text = CharField(widget=WSAutocompleteInput(api_url="/suggestions/"))
            choice = CharField(widget=WSAutocompleteSelect(api_url="/suggestions/"))

        media = MixedForm().media
        styles = "".join(media.render_css())
        scripts = "".join(media.render_js())
        self.assertEqual(styles.count("ws-base.min.css"), 1)
        self.assertEqual(scripts.count("ws-base.min.js"), 1)
        self.assertEqual(scripts.count("alpine.min.js"), 1)
        for script in ("ws-autocomplete-input.js", "ws-autocomplete-select.js"):
            self.assertLess(scripts.index("ws-base.min.js"), scripts.index(script))
            self.assertLess(scripts.index(script), scripts.index("alpine.min.js"))


class DemoTests(TestCase):
    def test_form_accepts_custom_text(self):
        response = self.client.post(reverse("autocomplete-demo"), {"country": "Atlantis"})
        self.assertContains(response, "Django received <strong>Atlantis</strong>")

    def test_form_renders_validation_errors(self):
        response = self.client.post(reverse("autocomplete-demo"), {"country": ""})
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, "This field is required.")

    def test_suggestions_return_paginated_search_results(self):
        url = reverse("country-suggestions")
        first_page = self.client.get(url, {"search": "Europe", "page_size": 2}).json()
        second_page = self.client.get(first_page["next"]).json()

        self.assertGreater(first_page["count"], 2)
        self.assertEqual(len(first_page["results"]), 2)
        self.assertEqual(len(second_page["results"]), 2)
        first_ids = {item["id"] for item in first_page["results"]}
        second_ids = {item["id"] for item in second_page["results"]}
        self.assertTrue(first_ids.isdisjoint(second_ids))
        self.assertTrue(all(item["region"] == "Europe" for item in second_page["results"]))
        self.assertIn("label", first_page["results"][0])

    def test_suggestions_include_countries_and_territories_worldwide(self):
        url = reverse("country-suggestions")
        self.assertEqual(self.client.get(url).json()["count"], 250)
        for code in ("ATA", "GUM", "PSE", "TWN", "XKX"):
            with self.subTest(code=code):
                result = self.client.get(url, {"search": code}).json()["results"]
                flagged_countries = {item["code"]: item["flag_url"] for item in result}
                self.assertEqual(flagged_countries.get(code), f"/static/demo/flags/{code.lower()}.png")

    def test_select_posts_country_id_and_renders_bound_label(self):
        japan = Country.objects.get(code="JPN")
        response = self.client.post(reverse("autocomplete-select-demo"), {"country": str(japan.pk)})
        self.assertContains(response, "Django received <strong>Japan</strong>")
        self.assertContains(response, 'for="id_country"')
        self.assertContains(response, 'value="Japan"')
        self.assertContains(response, 'aria-required="true"')
        self.assertContains(response, 'name="country"', count=1)
        detail = self.client.get(reverse("country-suggestion-detail", args=[japan.pk])).json()
        self.assertEqual(detail["label"], "Japan")

    def test_select_rejects_free_text_and_missing_choices(self):
        url = reverse("autocomplete-select-demo")
        self.assertContains(self.client.post(url, {"country": "Japan"}), "Select a valid choice.")
        self.assertContains(self.client.post(url, {"country": ""}), "This field is required.")

    def test_disabled_select_keeps_the_rendered_value(self):
        japan = Country.objects.get(code="JPN")
        form = CountrySelectForm({"country": "Atlantis"}, initial={"country": japan.pk})
        form.fields["country"].disabled = True
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["country"], japan)
        self.assertEqual(len(re.findall(r"<input\b[^>]*\sdisabled\b", str(form["country"]))), 2)

    def test_documentation_routes_render(self):
        self.assertContains(self.client.get(reverse("autocomplete-usage")), "form.media.js")
        self.assertContains(self.client.get(reverse("autocomplete-implementation")), "AbortController")
        self.assertContains(self.client.get(reverse("autocomplete-select-usage")), "ModelChoiceField")
        self.assertContains(self.client.get(reverse("autocomplete-select-implementation")), "commitValue")

    def test_pages_export_uses_project_prefix_and_contains_world_data(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            export_pages(output, "/wise-django-widgets")
            demo = (output / "index.html").read_text(encoding="utf-8")
            usage = (output / "docs" / "usage" / "index.html").read_text(encoding="utf-8")
            select = (output / "select" / "index.html").read_text(encoding="utf-8")
            countries = json.loads((output / "api" / "countries.json").read_bytes())

            self.assertIn('data-api-url="/wise-django-widgets/api/countries.json"', demo)
            self.assertIn('x-data="wsAutocompleteInput(loadSampleSuggestions)"', demo)
            self.assertNotIn("csrfmiddlewaretoken", demo)
            self.assertIn('href="/wise-django-widgets/docs/usage/"', demo)
            self.assertIn('href="/wise-django-widgets/api/countries.json"', usage)
            self.assertIn('x-data="wsAutocompleteSelect(loadSampleSuggestions)"', select)
            self.assertIn('/wise-django-widgets/static/wise_django_widgets/js/ws-base.min.js', select)
            self.assertIn('/wise-django-widgets/static/wise_django_widgets/css/ws-base.min.css', select)
            self.assertEqual(countries["count"], 250)
            self.assertEqual(len(countries["results"]), 250)
            for country in countries["results"]:
                flag = f"static/demo/flags/{country['code'].lower()}.png"
                self.assertEqual(country["flag_url"], f"/wise-django-widgets/{flag}")
                self.assertTrue((output / flag).is_file())
            self.assertTrue((output / "docs" / "implementation" / "index.html").is_file())
            self.assertTrue((output / "select" / "docs" / "usage" / "index.html").is_file())
            self.assertTrue((output / "select" / "docs" / "implementation" / "index.html").is_file())
            self.assertTrue((output / "static" / "demo" / "fonts" / "JetBrainsMono-OFL.txt").is_file())
            self.assertFalse((output / "static" / "rest_framework").exists())
