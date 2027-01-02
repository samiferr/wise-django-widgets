# Wise Django Widgets

Extra widgets for Django forms, built with Django, Django REST Framework, Alpine.js, and plain CSS.

## Autocomplete input

`WSAutocompleteInput` adds remote suggestions to a text field. The widget debounces searches, supports keyboard and pointer selection, and loads more results on scroll or by button. A selection fills the field with its label. A `CharField` can also accept any typed text.

`WSAutocompleteSelect` is a single-select picker ported from `OrcaDropdownInput`. Its search text filters the same suggestions, and the form submits the chosen ID. Pair it with a Django `ModelChoiceField` to validate the ID against a queryset.

`WSAutocompleteTableSelect` ports `OrcaTableDropdownInput`. It displays configurable columns in a table and submits the selected row’s ID.

`WSDatatable` ports `OrcaDatatable`. It displays paginated API rows with remote search, sortable columns, a filter drawer, and optional record links. Set `detail_sidebar_url`, `edit_sidebar_url`, or `delete_sidebar_url` to a view that renders an HTML fragment with a Django template, and that row action opens in a wide sidebar on the right. Drag the sidebar's left edge to resize it, or focus the edge and use the arrow keys. A sidebar form saves in place: answer `204` to close the sidebar and reload the table in place, with focus on the edited row (or the next row after a delete) and a success message. Set `create_dialog_url` to add a toolbar button that opens a create form the same way, in a centred dialog.

`wise_django_widgets.navigation` keeps a menu tree separate from its presentation. Build one shared `Navigation` from `NavigationLink` and `NavigationGroup` nodes, add `NavigationMixin` to views to resolve the tree per request, and render the bundled topbar or sidebar templates. Links and groups support icons, permissions, visibility, and active-state callbacks. `NavigationMixin` also adds `breadcrumbs`, the trail to the active link, which `wise_django_widgets/widgets/ws-breadcrumbs.html` renders. For a page below a menu entry, override `get_breadcrumbs`: `return breadcrumbs(items, invoice.number, url=reverse("invoice-list"))`.

`wise_django_widgets.tabs` renders tab links with a panel that loads each tab's HTML from a Django view. Build `Tabs([Tab("Overview", url_name="project-overview"), ...])` in a view, then render `{{ tabs }}` in the template and `{{ tabs.media.css }}` and `{{ tabs.media.js }}` with the page assets. A tab loads when first opened and keeps its content; pass `cache=False` to fetch on every visit. The active indicator slides between tabs, and motion is turned off when the visitor asks for reduced motion.

## Run the demo

From this checkout, install the library and start the local Django site. The demo uses SQLite and seeds all 249 ISO 3166-1 countries and territories plus Kosovo during migration. Alpine is bundled with the package.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python manage.py migrate
python manage.py runserver
```

- [Live demo](http://127.0.0.1:8000/)
- [Usage guide](http://127.0.0.1:8000/docs/usage/)
- [Implementation walkthrough](http://127.0.0.1:8000/docs/implementation/)
- [Select demo](http://127.0.0.1:8000/select/)
- [Select usage guide](http://127.0.0.1:8000/select/docs/usage/)
- [Select implementation walkthrough](http://127.0.0.1:8000/select/docs/implementation/)
- [Table select demo](http://127.0.0.1:8000/table-select/)
- [Table select usage guide](http://127.0.0.1:8000/table-select/docs/usage/)
- [Table select implementation walkthrough](http://127.0.0.1:8000/table-select/docs/implementation/)
- [Datatable demo](http://127.0.0.1:8000/datatable/)
- [Datatable usage guide](http://127.0.0.1:8000/datatable/docs/usage/)
- [Datatable implementation walkthrough](http://127.0.0.1:8000/datatable/docs/implementation/)
- [Simple data page pattern](http://127.0.0.1:8000/patterns/simple-data-page/)
- [Parent-child data page pattern](http://127.0.0.1:8000/patterns/parent-child-data-page/) (invoices and their lines, in [`demo/invoices.py`](demo/invoices.py))
- [Navigation demo](http://127.0.0.1:8000/navigation/)
- [Navigation usage guide](http://127.0.0.1:8000/navigation/docs/usage/)
- [Navigation implementation walkthrough](http://127.0.0.1:8000/navigation/docs/implementation/)
- [Tabs demo](http://127.0.0.1:8000/tabs/)
- [Tabs usage guide](http://127.0.0.1:8000/tabs/docs/usage/)

Run `python manage.py test demo` to check the widget, API, and documentation routes.

The [Orca design guide](https://samiferr.github.io/orca-design-system/guide-installation.html) is the visual reference for the demo and widget. The styles are implemented in plain CSS with `ws-` classes. The demo adapts country names, codes, and regions from [GeoNames](https://www.geonames.org/export/), licensed under [Creative Commons Attribution](https://creativecommons.org/licenses/by/4.0/). The flag PNGs are from [Flagpedia](https://flagpedia.net/download/images) and are stored under each entry’s three-letter code.

## Deploy the demo to GitHub Pages

In the repository’s **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. The [Pages workflow](.github/workflows/pages.yml) exports the demos and guides on pushes to `main`. The hosted previews load a static country dataset. Run Django locally to try form validation, DRF requests, and datatable record changes.

To build and preview the static site locally after running migrations:

```bash
python -m demo.export_pages --output /tmp/wise-demo
python -m http.server 8000 --directory /tmp/wise-demo
```

## Add it to a Django project

Install the library from this checkout with `python -m pip install .`. Add `wise_django_widgets`, `rest_framework`, and `django.contrib.staticfiles` to `INSTALLED_APPS` if needed. Pass a paginated DRF list URL to the widget.

```python
from django import forms
from django.urls import reverse_lazy

from wise_django_widgets.widgets import WSAutocompleteInput


class CountryForm(forms.Form):
    country = forms.CharField(
        widget=WSAutocompleteInput(api_url=reverse_lazy("country-suggestions"))
    )
```

Render `{{ form.media.css }}` in the page head, `{{ form.country }}` inside the form, and `{{ form.media.js }}` before the closing body tag. If the site already loads Alpine, load `wise_django_widgets/js/ws-base.min.js` followed by the widget scripts you use (`ws-autocomplete-input.js` and `ws-autocomplete-select.js`) before the existing Alpine script. Keep `{{ form.media.css }}` for the shared stylesheet.

The endpoint accepts `search`, `page`, and `page_size` and returns a `results` array with a unique `id` and a string `label` per item. `code`, `region`, and `flag_url` are optional. Set `next` to the URL of the next page or `null`. See the demo’s [DRF view and serializer](demo/api.py) and [URL configuration](demo/urls.py) for a working endpoint. The bundled `AutocompletePagination` accepts `page_size` and caps it at 50.

The widgets share `ws-base.min.js` and `ws-base.min.css`. The autocomplete widgets share [a Django template](wise_django_widgets/templates/wise_django_widgets/widgets/ws-autocomplete-base.html), and the datatable adds `ws-datatable.js` for its search, filters, and sort controls. The navigation widget ships with default [topbar](wise_django_widgets/templates/wise_django_widgets/widgets/ws-navigation-topbar.html) and [sidebar](wise_django_widgets/templates/wise_django_widgets/widgets/ws-navigation-sidebar.html) templates that projects can use or override. CSS selectors and theme properties use the `ws-` prefix.

When changing the shared assets, edit `ws-base.js` or `ws-base.css` and regenerate the minified copies:

```bash
npx --yes esbuild@0.25.12 wise_django_widgets/static/wise_django_widgets/js/ws-base.js --minify --outfile=wise_django_widgets/static/wise_django_widgets/js/ws-base.min.js
npx --yes esbuild@0.25.12 wise_django_widgets/static/wise_django_widgets/css/ws-base.css --minify --outfile=wise_django_widgets/static/wise_django_widgets/css/ws-base.min.css
```

## Publish to PyPI

Publishing is handled by the [publish workflow](.github/workflows/publish.yml) on every push to `main`. Before the first release, add a PyPI API token as a GitHub repository secret named `PYPI_API_TOKEN` under **Settings → Secrets and variables → Actions**; the workflow fails if the secret is missing.

For each release, the workflow increments the patch version in `pyproject.toml` (starting from `0.1.0`, the first bump is `0.1.1`), runs the demo tests, builds a wheel and source distribution, commits and pushes the version bump to `main`, and uploads both distributions to PyPI. The push uses GitHub’s `GITHUB_TOKEN`, so any `main` branch protection rules must allow Actions to write the commit.

To retry a failed release, rerun the workflow from the **Actions** tab. Reruns reuse the same version commit and skip distributions that were already uploaded. Queued pushes that are already included in a release commit are skipped.
