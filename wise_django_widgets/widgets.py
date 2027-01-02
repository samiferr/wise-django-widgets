from django import forms
from django.core.exceptions import ValidationError

from ._config import normalize_columns, normalize_filters


class _WidgetMedia:
    @property
    def media(self):
        return forms.Media(
            css={"all": ["wise_django_widgets/css/ws-base.min.css"]},
            js=[
                "wise_django_widgets/js/ws-base.min.js",
                f"wise_django_widgets/js/{self.component_script}.js",
                "wise_django_widgets/vendor/alpine.min.js",
            ],
        )


class _AutocompleteWidget(_WidgetMedia, forms.TextInput):
    def __init__(self, attrs=None, *, api_url, page_size, placeholder):
        super().__init__({
            "autocomplete": "off",
            "autocapitalize": "off",
            "spellcheck": "false",
            "placeholder": placeholder,
            **(attrs or {}),
        })
        self.api_url = api_url
        self.page_size = page_size

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        widget = context["widget"]
        input_attrs = widget["attrs"]
        input_class = input_attrs.get("class", "")
        input_attrs["class"] = f"ws-autocomplete__input {self.css_prefix}__input {input_class}".strip()
        widget["css_prefix"] = self.css_prefix
        widget["api_url"] = str(self.api_url)
        widget["page_size"] = self.page_size
        return context


class WSAutocompleteInput(_AutocompleteWidget):
    """A text input with suggestions from a paginated DRF endpoint."""

    css_prefix = "ws-autocomplete-input"
    component_script = css_prefix
    template_name = "wise_django_widgets/widgets/ws-autocomplete-input.html"

    def __init__(self, attrs=None, *, api_url, page_size=20, placeholder="Start typing..."):
        super().__init__(attrs, api_url=api_url, page_size=page_size, placeholder=placeholder)


class WSAutocompleteSelect(_AutocompleteWidget):
    """A single-select widget that submits the selected option's ID."""

    css_prefix = "ws-autocomplete-select"
    component_script = css_prefix
    template_name = "wise_django_widgets/widgets/ws-autocomplete-select.html"

    def __init__(self, attrs=None, *, api_url, page_size=20, placeholder="Search...", queryset=None, label_attr="name"):
        super().__init__(attrs, api_url=api_url, page_size=page_size, placeholder=placeholder)
        self.queryset = queryset
        self.label_attr = label_attr

    def _resolve_label(self, value):
        if self.queryset is None or value in (None, ""):
            return ""
        try:
            obj = self.queryset.filter(pk=value).first()
        except (TypeError, ValueError, ValidationError):
            return ""
        return str(getattr(obj, self.label_attr, obj)) if obj is not None else ""

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        widget = context["widget"]
        widget["initial_label"] = self._resolve_label(value)
        if widget["attrs"].pop("required", widget["required"]):
            widget["attrs"]["aria-required"] = "true"
        return context

    def use_required_attribute(self, initial):
        # Alpine validates the selected ID, independently of the visible search text.
        return False


class WSAutocompleteTableSelect(WSAutocompleteSelect):
    """A single-select autocomplete that displays options as table rows."""

    css_prefix = "ws-autocomplete-table-select"
    template_name = "wise_django_widgets/widgets/ws-autocomplete-table-select.html"

    def __init__(self, attrs=None, *, columns=None, **kwargs):
        super().__init__(attrs, **kwargs)
        self.columns = normalize_columns(columns)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["columns"] = self.columns
        return context


class WSDatatable(_WidgetMedia, forms.Widget):
    """A searchable, sortable table backed by a paginated JSON endpoint."""

    component_script = "ws-datatable"
    template_name = "wise_django_widgets/widgets/ws-datatable.html"

    def __init__(
        self,
        attrs=None,
        *,
        api_url,
        page_size=20,
        placeholder="Search...",
        columns=None,
        orderable=True,
        searchable=True,
        infinite_scroll=True,
        ordering="",
        detail_url=None,
        edit_url=None,
        delete_url=None,
        detail_sidebar_url=None,
        detail_title="Details",
        edit_sidebar_url=None,
        edit_title="Edit",
        delete_sidebar_url=None,
        delete_title="Delete",
        create_url=None,
        create_dialog_url=None,
        create_title="Add record",
        create_label="Add",
        created_message="Record created",
        empty_message="No results found",
        loading_message="Loading…",
        loading_delay=300,
        saving_message="Saving…",
        saved_message="Changes saved",
        deleted_message="Record deleted",
        end_message="No more data",
        filters=None,
        filter_attributes=None,
        filter_fields=None,
        filterable=None,
        filter_dialog_title="Filters",
        apply_filters_label="Apply",
        clear_filters_label="Clear",
        close_filters_label="Close",
    ):
        super().__init__(attrs)
        self.api_url = api_url
        self.columns = normalize_columns(columns)
        self.detail_url = detail_url
        self.edit_url = edit_url
        self.delete_url = delete_url
        self.detail_sidebar_url = detail_sidebar_url
        self.edit_sidebar_url = edit_sidebar_url
        self.delete_sidebar_url = delete_sidebar_url
        self.create_url = create_url
        self.create_dialog_url = create_dialog_url
        self.filterable = filterable
        self.filters = next((source for source in (
            filters, filter_attributes, filter_fields, getattr(columns, "filters", None)
        ) if source is not None), None)
        self.options = {
            "page_size": page_size,
            "placeholder": placeholder,
            "orderable": orderable,
            "searchable": searchable,
            "infinite_scroll": infinite_scroll,
            "ordering": ordering or "",
            "empty_message": empty_message,
            "loading_message": loading_message,
            "loading_delay": loading_delay,
            "saving_message": saving_message,
            "saved_message": saved_message,
            "deleted_message": deleted_message,
            "end_message": end_message,
            "detail_title": detail_title,
            "edit_title": edit_title,
            "delete_title": delete_title,
            "create_title": create_title,
            "create_label": create_label,
            "created_message": created_message,
            "filter_dialog_title": filter_dialog_title,
            "apply_filters_label": apply_filters_label,
            "clear_filters_label": clear_filters_label,
            "close_filters_label": close_filters_label,
        }

    @staticmethod
    def _action_url(template):
        url = str(template) if template else ""
        return url if "{id}" in url else url.replace("/0/", "/{id}/", 1)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        filters = normalize_filters(self.filters) if self.filterable is None or self.filterable else []
        actions = {
            name: self._action_url(getattr(self, name))
            for name in (
                "detail_url", "edit_url", "delete_url",
                "detail_sidebar_url", "edit_sidebar_url", "delete_sidebar_url",
            )
        }
        create_url = str(self.create_url) if self.create_url else ""
        create_dialog_url = str(self.create_dialog_url) if self.create_dialog_url else ""
        context["widget"].update(
            self.options,
            create_url=create_url,
            create_dialog_url=create_dialog_url,
            has_create=bool(create_url or create_dialog_url),
            api_url=str(self.api_url),
            columns=self.columns,
            flag_column=next((column["key"] for column in self.columns if column.get("format") != "id"), None),
            actions_after=next((column["key"] for column in self.columns if column.get("format") == "id"), None),
            filters=filters,
            has_sidebar=any(url for name, url in actions.items() if name.endswith("_sidebar_url")),
            has_actions=any(actions.values()),
            **actions,
        )
        return context
