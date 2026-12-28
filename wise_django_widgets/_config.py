from collections.abc import Mapping

from django.db.models import QuerySet


def normalize_columns(columns):
    normalized = []
    for column in columns or ():
        display = {}
        if isinstance(column, Mapping):
            if column.get("visible") is False:
                continue
            key = column.get("key")
            label = column.get("label", key)
            for attribute in ("align", "format", "orderable", "width", "css_class"):
                if attribute in column:
                    display[attribute] = column[attribute]
        elif isinstance(column, (tuple, list)):
            if not column:
                continue
            key = column[0]
            label = column[1] if len(column) > 1 else key
        else:
            key = label = column

        if key:
            normalized.append({"key": str(key), "label": str(label), **display})
    return normalized or [{"key": "label", "label": "Label"}]


SELECT_TYPES = {"select", "choice", "boolean"}
FILTER_TYPES = SELECT_TYPES | {"text", "search", "number", "date", "datetime", "datetime-local", "time"}


def _filter_choices(choices, queryset, value_attr, label_attr):
    if isinstance(choices, Mapping):
        choices = choices.items()
    normalized = {}
    for choice in choices or ():
        if isinstance(choice, Mapping):
            value = choice.get("value", choice.get("id"))
            label = choice.get("label", choice.get("name", value))
        elif isinstance(choice, (tuple, list)):
            if not choice:
                continue
            value = choice[0]
            label = choice[1] if len(choice) > 1 else value
        else:
            value = label = choice

        if value is not None:
            normalized[str(value)] = label

    if queryset is not None:
        for obj in queryset.all():
            value = getattr(obj, value_attr) if value_attr else obj.pk
            if label_attr:
                label = getattr(obj, label_attr)
            else:
                label = getattr(obj, "label", None) or getattr(obj, "name", None) or str(obj)
            if value is not None:
                normalized.setdefault(str(value), label)

    return list(normalized.items())


def normalize_filters(filters):
    if callable(filters):
        filters = filters()
    if isinstance(filters, Mapping):
        filters = [
            {"key": key, **(definition if isinstance(definition, Mapping) else {})}
            for key, definition in filters.items()
        ]

    normalized = []
    for definition in filters or ():
        if not isinstance(definition, Mapping) or definition.get("enabled") is False:
            continue
        key = definition.get("key") or definition.get("name") or definition.get("field")
        if not key:
            continue
        choices = definition.get("choices", definition.get("options"))
        queryset = definition.get("queryset")
        if queryset is None and isinstance(choices, QuerySet):
            queryset, choices = choices, None
        kind = definition.get("type") or definition.get("filter_type") or definition.get("input_type")
        kind = kind or ("select" if queryset is not None or choices is not None else "text")
        if kind not in FILTER_TYPES:
            raise ValueError(f"Unsupported datatable filter type {kind!r}")

        select = kind in SELECT_TYPES
        options = _filter_choices(choices, queryset, definition.get("value_attr"), definition.get("label_attr"))
        if kind == "boolean" and not options:
            options = [("true", "Yes"), ("false", "No")]
        attrs = definition.get("attrs")
        attrs = attrs if isinstance(attrs, Mapping) else {}
        normalized.append({
            "key": str(key),
            "label": definition.get("label") or str(key),
            "type": "datetime-local" if kind == "datetime" else kind,
            "select": select,
            "choices": options,
            "multiple": select and kind != "boolean" and bool(definition.get("multiple")),
            "empty_label": definition.get("empty_label", "All"),
            "placeholder": definition.get("placeholder", ""),
            "css_class": definition.get("css_class", ""),
            "attrs": {
                name: value for name, value in attrs.items()
                if name not in ("class", "name", "id", "type", "multiple", "data-filter-key")
            },
        })
    return normalized
