import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from django.forms import CharField, Form
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from wise_django_widgets.widgets import WSAutocompleteInput, WSAutocompleteSelect, WSAutocompleteTableSelect, WSDatatable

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

    def test_widgets_share_media_in_dependency_order(self):
        class MixedForm(Form):
            text = CharField(widget=WSAutocompleteInput(api_url="/suggestions/"))
            choice = CharField(widget=WSAutocompleteSelect(api_url="/suggestions/"))
            row = CharField(widget=WSAutocompleteTableSelect(api_url="/suggestions/"))
            table = CharField(widget=WSDatatable(api_url="/suggestions/"))

        media = MixedForm().media
        styles = "".join(media.render_css())
        scripts = "".join(media.render_js())
        self.assertEqual(styles.count("ws-base.min.css"), 1)
        self.assertEqual(scripts.count("ws-base.min.js"), 1)
        self.assertEqual(scripts.count("alpine.min.js"), 1)
        self.assertEqual(scripts.count("ws-autocomplete-select.js"), 1)
        for script in ("ws-autocomplete-input.js", "ws-autocomplete-select.js", "ws-datatable.js"):
            self.assertLess(scripts.index("ws-base.min.js"), scripts.index(script))
            self.assertLess(scripts.index(script), scripts.index("alpine.min.js"))

    def test_table_select_normalizes_visible_columns(self):
        widget = WSAutocompleteTableSelect(
            api_url="/suggestions/",
            columns=[
                "label",
                ("code", "ISO code"),
                {"key": "capital.name", "label": "Capital"},
                {"key": "region", "visible": False},
                (),
            ],
        )
        self.assertEqual(widget.columns, [
            {"key": "label", "label": "label"},
            {"key": "code", "label": "ISO code"},
            {"key": "capital.name", "label": "Capital"},
        ])
        self.assertIn('data-column-key="capital.name"', widget.render("country", None))

    def test_table_select_defaults_to_one_label_column(self):
        for columns in (None, [], [{"key": "code", "visible": False}]):
            with self.subTest(columns=columns):
                widget = WSAutocompleteTableSelect(api_url="/suggestions/", columns=columns)
                self.assertEqual(widget.columns, [{"key": "label", "label": "Label"}])

    def test_datatable_preserves_value_and_configures_columns_filters_and_actions(self):
        table = WSDatatable(
            api_url="/records/",
            columns=[{"key": "record.code", "label": "Code", "format": "code", "orderable": False}],
            filters={"active": {"type": "boolean"}},
            edit_url="/records/0/edit/",
        )
        html = table.render("table", "original value")
        self.assertIn('name="table" value="original value"', html)
        self.assertIn('data-column-key="record.code" data-format="code"', html)
        self.assertNotIn('data-sort-key="record.code"', html)
        self.assertIn('data-filter-key="active"', html)
        self.assertIn('<option value="false">No</option>', html)
        self.assertIn('data-url="/records/{id}/edit/"', html)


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
        for route in ("autocomplete-select-demo", "autocomplete-table-select-demo"):
            with self.subTest(route=route):
                url = reverse(route)
                self.assertContains(self.client.post(url, {"country": "Japan"}), "Select a valid choice.")
                self.assertContains(self.client.post(url, {"country": ""}), "This field is required.")

    def test_table_select_accepts_id_and_renders_grid_headers(self):
        japan = Country.objects.get(code="JPN")
        response = self.client.post(reverse("autocomplete-table-select-demo"), {"country": str(japan.pk)})
        self.assertContains(response, "Django received <strong>Japan</strong>")
        self.assertContains(response, 'aria-haspopup="grid"')
        self.assertContains(response, 'role="grid"')
        self.assertContains(response, '<th scope="col">ISO code</th>', html=True)
        self.assertContains(response, 'name="country"', count=1)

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
        self.assertContains(self.client.get(reverse("autocomplete-table-select-usage")), "ModelChoiceField")
        self.assertContains(self.client.get(reverse("autocomplete-table-select-implementation")), "cellValue")
        self.assertContains(self.client.get(reverse("datatable-usage")), "OrderingFilter")
        self.assertContains(self.client.get(reverse("datatable-implementation")), "controller.signal.aborted")

    def test_datatable_api_filters_orders_and_pages_rows(self):
        response = self.client.get(reverse("country-rows"), {
            "region": ["Europe", "Asia"], "code": "A", "ordering": "-code", "page_size": 2,
        }).json()
        next_page = self.client.get(response["next"]).json()
        rows = response["results"] + next_page["results"]
        codes = [row["code"] for row in rows]
        self.assertEqual(len(codes), 4)
        self.assertEqual(codes, sorted(set(codes), reverse=True))
        self.assertTrue(all("A" in code for code in codes))
        self.assertTrue(all(row["region"] in {"Europe", "Asia"} for row in rows))

    def test_datatable_local_record_actions(self):
        datatable = reverse("datatable-demo")
        create = reverse("datatable-country-create")
        response = self.client.post(create, {"name": "Example", "code": "zzz", "region": "Example region"})
        self.assertRedirects(response, datatable)
        country = Country.objects.get(code="ZZZ")
        details = reverse("datatable-country-details", args=[country.pk])
        edit = reverse("datatable-country-edit", args=[country.pk])
        delete = reverse("datatable-country-delete", args=[country.pk])
        self.assertContains(self.client.get(details), "Example region")
        self.assertRedirects(self.client.post(edit, {"name": "Updated", "code": "ZZZ", "region": "Example region"}), datatable)
        self.assertContains(self.client.get(delete), "Delete Updated?")
        self.assertTrue(Country.objects.filter(pk=country.pk, name="Updated").exists())
        self.assertRedirects(self.client.post(delete), datatable)
        self.assertFalse(Country.objects.filter(pk=country.pk).exists())

    def test_datatable_sidebar_returns_an_html_fragment(self):
        japan = Country.objects.get(code="JPN")
        response = self.client.get(reverse("datatable-country-sidebar", args=[japan.pk]))
        self.assertContains(response, "<h3>Japan</h3>", html=True)
        self.assertContains(response, 'data-sidebar-action="edit"')
        self.assertNotContains(response, "<html")
        demo = self.client.get(reverse("datatable-demo"))
        for action, path in (("details", "sidebar"), ("edit", "edit/sidebar"), ("delete", "delete/sidebar")):
            self.assertContains(demo, f'data-{action}-url="/datatable/countries/{{id}}/{path}/"')
        self.assertContains(demo, 'class="ws-datatable__sidebar"')

    def test_datatable_sidebar_is_optional(self):
        html = WSDatatable(api_url="/records/", detail_url="/records/0/").render("table", None)
        self.assertNotIn("ws-datatable__sidebar", html)
        self.assertNotIn("openSidebar", html)
        html = WSDatatable(api_url="/records/", detail_sidebar_url="/records/0/panel/").render("table", None)
        self.assertIn('data-url="/records/{id}/panel/"', html)
        self.assertIn('data-details-page=""', html)
        self.assertNotIn("data-edit-url", html)

    def test_datatable_create_dialog_is_optional(self):
        html = WSDatatable(api_url="/records/").render("table", None)
        self.assertNotIn('data-action="create"', html)
        html = WSDatatable(api_url="/records/", create_url="/records/new/", searchable=False).render("table", None)
        self.assertIn('href="/records/new/"', html)
        self.assertNotIn("ws-datatable__dialog", html)
        html = WSDatatable(api_url="/records/", create_dialog_url="/records/new/panel/").render("table", None)
        self.assertIn('data-create-url="/records/new/panel/"', html)
        self.assertIn("openSidebar($event, 'create')", html)
        self.assertNotIn("ws-datatable__sidebar\"", html)

    def test_datatable_dialog_creates_records(self):
        client = Client(enforce_csrf_checks=True)
        create = reverse("datatable-country-create-dialog")
        demo = client.get(reverse("datatable-demo"))
        self.assertContains(demo, f'data-create-url="{create}"')
        self.assertContains(demo, 'class="ws-datatable__dialog"')

        response = client.get(create)
        self.assertContains(response, 'name="code"')
        self.assertNotContains(response, "<html")
        token = {"csrfmiddlewaretoken": str(response.context["csrf_token"])}
        data = {"name": "Example", "code": "zzz", "region": "Example region"}
        self.assertEqual(client.post(create, data).status_code, 403)

        invalid = client.post(create, {**data, **token, "code": "1"})
        self.assertContains(invalid, "Enter a three-letter country code.")
        self.assertFalse(Country.objects.filter(name="Example").exists())
        self.assertEqual(client.post(create, {**data, **token}).status_code, 204)
        self.assertTrue(Country.objects.filter(code="ZZZ").exists())

    def test_datatable_sidebar_edits_and_deletes_records(self):
        client = Client(enforce_csrf_checks=True)
        country = Country.objects.create(name="Example", code="ZZZ", region="Example region")
        edit = reverse("datatable-country-edit-sidebar", args=[country.pk])
        delete = reverse("datatable-country-delete-sidebar", args=[country.pk])

        response = client.get(edit)
        self.assertContains(response, 'value="Example"')
        self.assertNotContains(response, "<html")
        token = {"csrfmiddlewaretoken": str(response.context["csrf_token"])}
        data = {"name": "Updated", "code": "ZZZ", "region": "Example region"}
        self.assertEqual(client.post(edit, data).status_code, 403)

        invalid = client.post(edit, {**data, **token, "code": "1"})
        self.assertContains(invalid, "Enter a three-letter country code.")
        self.assertNotContains(invalid, "<html")
        self.assertEqual(client.post(edit, {**data, **token}).status_code, 204)
        self.assertTrue(Country.objects.filter(pk=country.pk, name="Updated").exists())

        self.assertContains(client.get(delete), "Delete Updated?")
        self.assertTrue(Country.objects.filter(pk=country.pk).exists())
        self.assertEqual(client.post(delete, token).status_code, 204)
        self.assertFalse(Country.objects.filter(pk=country.pk).exists())

    def test_pages_export_uses_project_prefix_and_contains_world_data(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            export_pages(output, "/wise-django-widgets")
            demo = (output / "index.html").read_text(encoding="utf-8")
            usage = (output / "docs" / "usage" / "index.html").read_text(encoding="utf-8")
            select = (output / "select" / "index.html").read_text(encoding="utf-8")
            table_select = (output / "table-select" / "index.html").read_text(encoding="utf-8")
            datatable = (output / "datatable" / "index.html").read_text(encoding="utf-8")
            countries = json.loads((output / "api" / "countries.json").read_bytes())

            self.assertIn('data-api-url="/wise-django-widgets/api/countries.json"', demo)
            self.assertIn('x-data="wsAutocompleteInput(loadSampleSuggestions)"', demo)
            self.assertNotIn("csrfmiddlewaretoken", demo)
            self.assertIn('href="/wise-django-widgets/docs/usage/"', demo)
            self.assertIn('href="/wise-django-widgets/api/countries.json"', usage)
            self.assertIn('x-data="wsAutocompleteSelect(loadSampleSuggestions)"', select)
            self.assertIn('/wise-django-widgets/static/wise_django_widgets/js/ws-base.min.js', select)
            self.assertIn('/wise-django-widgets/static/wise_django_widgets/css/ws-base.min.css', select)
            self.assertIn('x-data="wsAutocompleteSelect(loadSampleSuggestions)"', table_select)
            self.assertIn('aria-haspopup="grid"', table_select)
            self.assertIn('href="/wise-django-widgets/table-select/docs/usage/"', table_select)
            self.assertIn('x-data="wsDatatable(loadSampleSuggestions)"', datatable)
            self.assertIn('data-url="/wise-django-widgets/datatable/countries/{id}/"', datatable)
            self.assertNotIn('data-url="/wise-django-widgets/datatable/countries/{id}/edit/"', datatable)
            self.assertIn('data-create-url="/wise-django-widgets/datatable/countries/create/dialog/"', datatable)
            create = (output / "datatable" / "countries" / "create" / "dialog" / "index.html").read_text(encoding="utf-8")
            self.assertIn("static preview cannot save", create)
            self.assertNotIn("csrfmiddlewaretoken", create)
            self.assertEqual(countries["count"], 250)
            self.assertEqual(len(countries["results"]), 250)
            for country in countries["results"]:
                flag = f"static/demo/flags/{country['code'].lower()}.png"
                self.assertEqual(country["flag_url"], f"/wise-django-widgets/{flag}")
                self.assertTrue((output / flag).is_file())
            self.assertTrue((output / "docs" / "implementation" / "index.html").is_file())
            self.assertTrue((output / "select" / "docs" / "usage" / "index.html").is_file())
            self.assertTrue((output / "select" / "docs" / "implementation" / "index.html").is_file())
            self.assertTrue((output / "table-select" / "docs" / "usage" / "index.html").is_file())
            self.assertTrue((output / "table-select" / "docs" / "implementation" / "index.html").is_file())
            self.assertTrue((output / "datatable" / "docs" / "implementation" / "index.html").is_file())
            japan = next(row for row in countries["results"] if row["code"] == "JPN")
            record = output / "datatable" / "countries" / str(japan["id"]) / "index.html"
            self.assertIn("Japan", record.read_text(encoding="utf-8"))
            fragment = (record.parent / "sidebar" / "index.html").read_text(encoding="utf-8")
            self.assertIn("Japan", fragment)
            self.assertNotIn("<html", fragment)
            for action in ("edit", "delete"):
                form = (record.parent / action / "sidebar" / "index.html").read_text(encoding="utf-8")
                self.assertIn("static preview cannot save", form)
                self.assertIn(" disabled", form)
                self.assertNotIn("csrfmiddlewaretoken", form)
            self.assertTrue((output / "static" / "demo" / "fonts" / "JetBrainsMono-OFL.txt").is_file())
            self.assertFalse((output / "static" / "rest_framework").exists())
