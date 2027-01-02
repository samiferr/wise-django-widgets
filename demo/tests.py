import json
from decimal import Decimal
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from django.forms import CharField, Form
from django.template.loader import render_to_string
from django.test import Client, RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse
from django.views.generic.base import ContextMixin

from wise_django_widgets.navigation import Navigation, breadcrumbs, NavigationGroup, NavigationLink, NavigationMixin
from wise_django_widgets.tabs import Tab, Tabs
from wise_django_widgets.widgets import WSAutocompleteInput, WSAutocompleteSelect, WSAutocompleteTableSelect, WSDatatable

from .export_pages import export_pages
from .forms import CountrySelectForm
from .models import Country, Invoice, InvoiceLine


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


class FakeUser:
    def __init__(self, *permissions, is_staff=False):
        self.permissions = set(permissions)
        self.is_staff = is_staff

    def has_perm(self, permission):
        return permission in self.permissions

    def has_perms(self, permissions):
        return all(permission in self.permissions for permission in permissions)


class HasPermOnlyUser:
    def __init__(self, permission, is_staff=False):
        self.permission = permission
        self.is_staff = is_staff

    def has_perm(self, permission):
        return permission == self.permission


class NavigationTests(SimpleTestCase):
    def request_for(self, path, user=None):
        request = RequestFactory().get(path)
        if user is not None:
            request.user = user
        return request

    def test_resolve_filters_permissions_visibility_and_empty_groups(self):
        tree = Navigation([
            NavigationLink("Public", "/public/"),
            NavigationLink("Admin", "/admin/", permissions="auth.view_user"),
            NavigationGroup("Empty", [NavigationLink("Hidden", "/hidden/", visible=False)]),
            NavigationGroup("Nested", [
                NavigationGroup("Child group", [
                    NavigationLink("Secret", "/secret/", permissions="reports.view"),
                    NavigationLink("Visible", "/visible/"),
                ]),
            ]),
        ])

        items = tree.resolve(self.request_for("/public/", FakeUser("auth.view_user")))
        self.assertEqual([item.label for item in items], ["Public", "Admin", "Nested"])
        self.assertEqual([child.label for child in items[2].children], ["Child group"])
        self.assertEqual([child.label for child in items[2].children[0].children], ["Visible"])

        public_only = tree.resolve(self.request_for("/public/"))
        self.assertEqual([item.label for item in public_only], ["Public", "Nested"])
        self.assertEqual([child.label for child in public_only[1].children[0].children], ["Visible"])

    def test_permissions_accept_callable_lists_and_has_perm_fallback(self):
        tree = Navigation([
            NavigationLink("Staff", "/staff/", permissions=lambda request: request.user.is_staff),
            NavigationLink("Reports", "/reports/", permissions="reports.view"),
            NavigationLink("Docs", "/docs/", permissions=["docs.view", "docs.edit"]),
        ])

        staff = FakeUser("reports.view", "docs.view", "docs.edit", is_staff=True)
        self.assertEqual(
            [item.label for item in tree.resolve(self.request_for("/staff/", staff))],
            ["Staff", "Reports", "Docs"],
        )

        limited = FakeUser("reports.view")
        self.assertEqual(
            [item.label for item in tree.resolve(self.request_for("/staff/", limited))],
            ["Reports"],
        )

        fallback = HasPermOnlyUser("reports.view")
        self.assertEqual(
            [item.label for item in tree.resolve(self.request_for("/staff/", fallback))],
            ["Reports"],
        )

    def test_path_matching_marks_links_and_groups_active(self):
        tree = Navigation([
            NavigationLink("Home", "/"),
            NavigationGroup("Reports", [
                NavigationLink("Sales", "/reports/sales/"),
                NavigationLink("Docs", "/reports/docs/"),
            ]),
            NavigationLink("External", "https://example.com/"),
        ])

        for path in ("/reports/sales?page=2", "/reports/sales/", "/reports/sales"):
            with self.subTest(path=path):
                items = tree.resolve(self.request_for(path))
                self.assertFalse(items[0].active)
                self.assertTrue(items[1].active)
                self.assertTrue(items[1].children[0].active)
                self.assertFalse(items[1].children[1].active)
                self.assertFalse(items[2].active)

        home = tree.resolve(self.request_for("/"))
        self.assertTrue(home[0].active)
        self.assertFalse(home[1].active)
        self.assertFalse(home[2].active)

    def test_explicit_and_callable_active_values_override_path_matching(self):
        tree = Navigation([
            NavigationLink("Always", "/one/", active=True),
            NavigationLink("Never", "/two/", active=False),
            NavigationLink("Callable", "/three/", active=lambda request: request.path.startswith("/admin/")),
            NavigationGroup("Group", [NavigationLink("Child", "/child/")], active=True),
        ])
        items = tree.resolve(self.request_for("/admin/other/"))
        self.assertTrue(items[0].active)
        self.assertFalse(items[1].active)
        self.assertTrue(items[2].active)
        self.assertTrue(items[3].active)

    def test_url_name_reverses_routes_and_validates_link_arguments(self):
        tree = Navigation([NavigationLink("Country", url_name="datatable-country-details", kwargs={"pk": 7})])
        item = tree.resolve(self.request_for("/datatable/countries/7/"))[0]
        self.assertEqual(item.url, reverse("datatable-country-details", kwargs={"pk": 7}))
        self.assertTrue(item.active)

        with self.assertRaises(ValueError):
            NavigationLink("Both", "/x/", url_name="x")
        with self.assertRaises(ValueError):
            NavigationLink("Neither")
        with self.assertRaises(TypeError):
            Navigation().add("not a node")
        with self.assertRaises(TypeError):
            NavigationGroup("Group", ["not a node"])

    def test_breadcrumbs_follow_the_active_link_or_a_given_url(self):
        tree = Navigation([
            NavigationLink("Home", "/"),
            NavigationGroup("Reports", [NavigationGroup("Money", [NavigationLink("Sales", "/sales/")])]),
        ])
        items = tree.resolve(self.request_for("/sales/"))
        self.assertEqual(
            [(crumb.label, crumb.url, crumb.current) for crumb in breadcrumbs(items)],
            [("Reports", "", False), ("Money", "", False), ("Sales", "/sales/", True)],
        )
        items = tree.resolve(self.request_for("/sales/7/"))
        self.assertEqual(breadcrumbs(items), ())
        trail = breadcrumbs(items, "Order 7", url="/sales/")
        self.assertEqual([crumb.label for crumb in trail], ["Reports", "Money", "Sales", "Order 7"])
        self.assertEqual([crumb.current for crumb in trail], [False, False, False, True])

    def test_register_nodes_dynamically_and_snapshot_resolution(self):
        tree = Navigation()
        tree.link("First", "/first/")
        second = NavigationLink("Second", "/second/")
        tree.register(second)
        group = tree.group("Group", [NavigationLink("Child", "/child/")])
        group.link("Nested", "/nested/")
        self.assertEqual(len(tree), 3)

        items = tree.resolve(self.request_for("/first/"))
        self.assertEqual([item.label for item in items], ["First", "Second", "Group"])
        self.assertEqual([child.label for child in items[2].children], ["Child", "Nested"])

        group.link("Later", "/later/")
        tree.add(NavigationLink("Third", "/third/"))
        self.assertEqual(len(items), 3)
        self.assertEqual([child.label for child in items[2].children], ["Child", "Nested"])

        tree.remove(second)
        self.assertEqual(
            [item.label for item in tree.resolve(self.request_for("/first/"))],
            ["First", "Group", "Third"],
        )
        tree.clear()
        self.assertEqual(tree.resolve(self.request_for("/first/")), ())

    def test_navigation_mixin_adds_resolved_items_and_honors_context_name(self):
        tree = Navigation([NavigationLink("First", "/first/")])

        class PageView(NavigationMixin, ContextMixin):
            navigation = tree
            navigation_context_name = "menu"

        view = PageView()
        view.request = self.request_for("/first/")
        context = view.get_context_data(existing="value")
        self.assertEqual(context["existing"], "value")
        self.assertEqual([item.label for item in context["menu"]], ["First"])
        self.assertTrue(context["menu"][0].active)
        self.assertEqual(view.get_context_data(menu=("custom",))["menu"], ("custom",))

        class EmptyView(NavigationMixin, ContextMixin):
            pass

        empty = EmptyView()
        empty.request = self.request_for("/")
        self.assertEqual(empty.get_context_data()["navigation"], ())

    def test_default_templates_render_topbar_and_sidebar_from_items(self):
        tree = Navigation([
            NavigationLink("Home", "/", icon="⌂"),
            NavigationGroup("Reports", [
                NavigationLink("Sales", "/sales/", css_class="promo", metadata={"badge": "new"}),
                NavigationGroup("More", [NavigationLink("Stock", "/stock/")]),
            ]),
        ])
        items = tree.resolve(self.request_for("/sales/"))
        self.assertTrue(items[0].is_link)
        self.assertFalse(items[0].is_group)
        self.assertTrue(items[1].is_group)
        self.assertTrue(items[1].has_children)
        self.assertEqual(items[1].children[0].metadata, {"badge": "new"})

        topbar = render_to_string(
            "wise_django_widgets/widgets/ws-navigation-topbar.html",
            {"items": items, "navigation_label": "Main menu"},
        )
        self.assertIn('<nav class="ws-navigation ws-navigation--topbar" aria-label="Main menu">', topbar)
        self.assertIn('<details class="ws-navigation__dropdown" name="ws-navigation-topbar">', topbar)
        self.assertEqual(topbar.count('name="ws-navigation-topbar"'), 1)
        self.assertIn('<summary class="ws-navigation__group-label">', topbar)
        self.assertIn('href="/sales/" aria-current="page"', topbar)
        self.assertIn('class="ws-navigation__link ws-navigation__link--active promo"', topbar)
        self.assertIn('<span class="ws-navigation__icon" aria-hidden="true">⌂</span>', topbar)
        self.assertIn("ws-navigation__item--active", topbar)

        sidebar = render_to_string(
            "wise_django_widgets/widgets/ws-navigation-sidebar.html",
            {"items": items, "navigation_label": "Sidebar menu"},
        )
        self.assertIn('<nav class="ws-navigation ws-navigation--sidebar" aria-label="Sidebar menu">', sidebar)
        self.assertIn('<span class="ws-navigation__section-label">', sidebar)
        self.assertIn("ws-navigation__section--active", sidebar)
        self.assertIn('class="ws-navigation__link ws-navigation__link--active promo" href="/sales/" aria-current="page"', sidebar)
        self.assertIn("ws-navigation__group-label", sidebar)
        self.assertIn('href="/stock/"', sidebar)

        default_topbar = render_to_string("wise_django_widgets/widgets/ws-navigation-topbar.html", {"items": items})
        self.assertIn('aria-label="Site navigation"', default_topbar)
        from_context = render_to_string("wise_django_widgets/widgets/ws-navigation-topbar.html", {"navigation": items})
        self.assertIn('href="/sales/" aria-current="page"', from_context)
        sidebar_from_context = render_to_string(
            "wise_django_widgets/widgets/ws-navigation-sidebar.html",
            {"navigation": items},
        )
        self.assertIn('href="/stock/"', sidebar_from_context)

    def test_templates_escape_labels_urls_and_icons(self):
        tree = Navigation([NavigationLink("<script>", "/search/?q=1&x=2", icon="<b>")])
        html = render_to_string(
            "wise_django_widgets/widgets/ws-navigation-sidebar.html",
            {"items": tree.resolve(self.request_for("/"))},
        )
        self.assertNotIn("<script>", html)
        self.assertNotIn("<b>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;b&gt;", html)
        self.assertIn("/search/?q=1&amp;x=2", html)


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
        self.assertContains(self.client.get(reverse("navigation-usage")), "NavigationMixin")
        self.assertContains(self.client.get(reverse("navigation-implementation")), "resolve(request)")

    def test_navigation_demo_uses_shared_topbar_and_previews(self):
        response = self.client.get(reverse("navigation-demo"))
        self.assertContains(response, 'class="ws-navigation ws-navigation--topbar"')
        self.assertContains(response, 'class="ws-navigation ws-navigation--sidebar"')
        self.assertContains(response, 'aria-label="Widget documentation"')
        self.assertContains(response, 'aria-label="Example topbar navigation"')
        self.assertContains(response, 'href="/navigation/" aria-current="page"')
        self.assertContains(response, "wise_django_widgets/css/ws-base.min.css")
        home = self.client.get(reverse("autocomplete-demo"))
        self.assertContains(home, 'href="/" aria-current="page"')

    def test_simple_data_page_has_a_title_and_the_full_datatable(self):
        response = self.client.get(reverse("simple-data-page"))
        self.assertContains(response, "<h1>Countries</h1>", html=True)
        self.assertContains(response, 'href="/patterns/simple-data-page/" aria-current="page"')
        for hook in (
            "ws-datatable__search-input", "data-create-url=", 'class="ws-datatable__dialog"',
            'class="ws-datatable__sidebar"', "data-details-url=", "data-edit-url=", "data-delete-url=",
        ):
            self.assertContains(response, hook)

    def test_parent_child_page_loads_both_tables_and_the_tabs_once(self):
        response = self.client.get(reverse("parent-child-data-page"))
        self.assertContains(response, "<h1>Invoices</h1>", html=True)
        self.assertContains(response, 'data-details-url="/patterns/parent-child-data-page/{id}/sidebar/"')
        for script in ("ws-datatable.js", "ws-tabs.js", "alpine.min.js"):
            self.assertContains(response, script, count=1)
        invoice = Invoice.objects.first()
        record = self.client.get(reverse("invoice-sidebar", args=[invoice.pk]))
        self.assertContains(record, reverse("invoice-tab-lines", args=[invoice.pk]))
        lines = self.client.get(reverse("invoice-tab-lines", args=[invoice.pk]))
        self.assertContains(lines, f'data-api-url="{reverse("invoice-line-rows", args=[invoice.pk])}"')
        self.assertContains(lines, f"/{invoice.pk}/lines/{{id}}/edit/")
        self.assertNotContains(lines, "<html")

    def test_invoice_page_breadcrumbs_lead_back_to_the_list(self):
        invoice = Invoice.objects.first()
        response = self.client.get(reverse("invoice-details", args=[invoice.pk]))
        self.assertContains(response, f'<a href="{reverse("parent-child-data-page")}">Parent-child data page</a>')
        self.assertContains(response, f'<span aria-current="page">{invoice.number}</span>')

    def test_invoice_lines_stay_within_their_invoice(self):
        first, second = Invoice.objects.order_by("id")[:2]
        rows = self.client.get(reverse("invoice-line-rows", args=[first.pk])).json()["results"]
        self.assertEqual({row["id"] for row in rows}, set(first.lines.values_list("id", flat=True)))
        foreign = second.lines.first()
        for route in ("invoice-line-edit", "invoice-line-delete"):
            url = reverse(route, args=[first.pk, foreign.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(InvoiceLine.objects.filter(pk=foreign.pk).exists())

        response = self.client.post(reverse("invoice-line-create", args=[first.pk]), {
            "description": "Extra", "quantity": 2, "unit_price": "10.50", "invoice": second.pk,
        })
        self.assertEqual(response.status_code, 204)
        line = InvoiceLine.objects.get(pk=response["X-Record-Id"])
        self.assertEqual(line.invoice, first)
        row = self.client.get(reverse("invoice-rows"), {"search": first.number}).json()["results"][0]
        self.assertEqual(Decimal(row["total"]), sum(item.quantity * item.unit_price for item in first.lines.all()))
        self.assertEqual(row["line_count"], first.lines.count())

    def test_datatable_id_column_leaves_the_flag_with_the_name(self):
        widget = WSDatatable(api_url="/records/", columns=[{"key": "id", "format": "id"}, "name"])
        self.assertEqual(widget.get_context("table", None, {})["widget"]["flag_column"], "name")
        rows = self.client.get(reverse("country-rows"), {"ordering": "-id", "page_size": 2}).json()["results"]
        self.assertGreater(rows[0]["id"], rows[1]["id"])

    def test_datatable_row_actions_sit_in_a_menu_after_the_id_column(self):
        options = {"api_url": "/records/", "edit_url": "/records/0/edit/"}
        html = WSDatatable(columns=[{"key": "id", "format": "id"}, "name"], **options).render("table", None)
        self.assertIn('class="ws-datatable__menu" popover', html)
        self.assertLess(html.index('data-column-key="id"'), html.index("ws-datatable__menu-button"))
        self.assertLess(html.index("ws-datatable__menu-button"), html.index('data-column-key="name"'))
        html = WSDatatable(columns=["name"], **options).render("table", None)
        self.assertLess(html.index('data-column-key="name"'), html.index("ws-datatable__menu-button"))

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
        self.assertContains(demo, 'class="ws-datatable__resize"')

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
        created = client.post(create, {**data, **token})
        self.assertEqual(created.status_code, 204)
        self.assertEqual(created["X-Record-Id"], str(Country.objects.get(code="ZZZ").pk))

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

    def test_tabs_render_links_panels_and_fragments(self):
        response = self.client.get(reverse("tabs-demo"))
        self.assertContains(response, 'role="tab"', count=3)
        self.assertContains(response, 'role="tabpanel"', count=3)
        self.assertContains(response, f'href="{reverse("tabs-regions")}"')
        self.assertContains(response, "wise_django_widgets/js/ws-tabs.js")
        self.assertContains(response, "alpine.min.js", count=1)
        for route in ("tabs-overview", "tabs-regions", "tabs-countries"):
            self.assertNotContains(self.client.get(reverse(route)), "<html")

    def test_tabs_reject_invalid_definitions(self):
        tab = Tab("One", "/one/")
        for build in (
            lambda: Tabs([]),
            lambda: Tabs([tab, tab]),
            lambda: Tabs([tab], active="missing"),
            lambda: Tab("One"),
            lambda: Tab("\u2026", "/one/"),
        ):
            with self.assertRaises(ValueError):
                build()

    def test_pages_export_uses_project_prefix_and_contains_world_data(self):
        with TemporaryDirectory() as directory:
            output = Path(directory)
            export_pages(output, "/wise-django-widgets")
            demo = (output / "index.html").read_text(encoding="utf-8")
            usage = (output / "docs" / "usage" / "index.html").read_text(encoding="utf-8")
            select = (output / "select" / "index.html").read_text(encoding="utf-8")
            table_select = (output / "table-select" / "index.html").read_text(encoding="utf-8")
            datatable = (output / "datatable" / "index.html").read_text(encoding="utf-8")
            navigation = (output / "navigation" / "index.html").read_text(encoding="utf-8")
            navigation_usage = (output / "navigation" / "docs" / "usage" / "index.html").read_text(encoding="utf-8")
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
            simple = (output / "patterns" / "simple-data-page" / "index.html").read_text(encoding="utf-8")
            self.assertIn('x-data="wsDatatable(loadSampleSuggestions)"', simple)
            self.assertNotIn('data-url="/wise-django-widgets/datatable/countries/{id}/edit/"', simple)
            invoice = Invoice.objects.first()
            invoices = output / "patterns" / "parent-child-data-page"
            self.assertIn('data-api-url="/wise-django-widgets/api/invoices.json"',
                          (invoices / "index.html").read_text(encoding="utf-8"))
            lines_tab = (invoices / str(invoice.pk) / "lines-tab" / "index.html").read_text(encoding="utf-8")
            self.assertIn('x-data="wsDatatable(loadSampleSuggestions)"', lines_tab)
            self.assertTrue((output / "api" / "invoices" / str(invoice.pk) / "lines.json").is_file())
            self.assertIn('class="ws-navigation ws-navigation--topbar"', navigation)
            self.assertIn('class="ws-navigation ws-navigation--sidebar"', navigation)
            self.assertIn('href="/wise-django-widgets/navigation/" aria-current="page"', navigation)
            self.assertIn('href="/wise-django-widgets/navigation/docs/usage/" aria-current="page"', navigation_usage)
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
            self.assertTrue((output / "navigation" / "docs" / "usage" / "index.html").is_file())
            self.assertTrue((output / "navigation" / "docs" / "implementation" / "index.html").is_file())
            tabs = (output / "tabs" / "index.html").read_text(encoding="utf-8")
            self.assertIn('href="/wise-django-widgets/tabs/regions/"', tabs)
            self.assertTrue((output / "tabs" / "regions" / "index.html").is_file())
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
