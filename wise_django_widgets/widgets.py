from django import forms
from django.core.exceptions import ValidationError


class _AutocompleteWidget(forms.TextInput):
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

    @property
    def media(self):
        return forms.Media(
            css={"all": ["wise_django_widgets/css/ws-base.min.css"]},
            js=[
                "wise_django_widgets/js/ws-base.min.js",
                f"wise_django_widgets/js/{self.css_prefix}.js",
                "wise_django_widgets/vendor/alpine.min.js",
            ],
        )


class WSAutocompleteInput(_AutocompleteWidget):
    """A text input with suggestions from a paginated DRF endpoint."""

    css_prefix = "ws-autocomplete-input"
    template_name = "wise_django_widgets/widgets/ws-autocomplete-input.html"

    def __init__(self, attrs=None, *, api_url, page_size=20, placeholder="Start typing..."):
        super().__init__(attrs, api_url=api_url, page_size=page_size, placeholder=placeholder)


class WSAutocompleteSelect(_AutocompleteWidget):
    """A single-select widget that submits the selected option's ID."""

    css_prefix = "ws-autocomplete-select"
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
