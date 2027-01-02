"""Tab links with a panel that loads each tab's HTML from a Django view."""
from django import forms
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.text import slugify


class Tab:
    """One tab: a label and the URL of a view that returns an HTML fragment."""

    def __init__(self, label, url=None, *, url_name=None, args=(), kwargs=None, id=None, icon=""):
        if (url is None) == (url_name is None):
            raise ValueError("Pass either url or url_name to Tab.")
        self.label = label
        self._url = url
        self.url_name = url_name
        self.args = args
        self.kwargs = kwargs
        # Pass an id when the label is translated or has no ASCII letters.
        self.id = id or slugify(str(label))
        if not self.id:
            raise ValueError(f"Pass an id to Tab {label!r}.")
        self.icon = icon

    @property
    def url(self):
        if self.url_name is None:
            return str(self._url)
        return reverse(self.url_name, args=self.args, kwargs=self.kwargs)


class Tabs:
    """A set of tabs. Render with ``{{ tabs }}`` and ``{{ tabs.media }}``."""

    template_name = "wise_django_widgets/widgets/ws-tabs.html"

    def __init__(
        self,
        tabs,
        *,
        name="ws-tabs",
        label="Sections",
        active=None,
        cache=True,
        loading_delay=200,
        loading_message="Loading…",
        error_message="Could not load this tab.",
        retry_label="Retry",
    ):
        self.tabs = tuple(tabs)
        ids = [tab.id for tab in self.tabs]
        if not ids:
            raise ValueError("Tabs needs at least one Tab.")
        if len(set(ids)) != len(ids):
            raise ValueError("Tab ids must be unique.")
        if active is not None and active not in ids:
            raise ValueError(f"Unknown active tab {active!r}.")
        self.active = active or ids[0]
        self.name = name
        self.label = label
        self.cache = cache
        self.loading_delay = loading_delay
        self.loading_message = loading_message
        self.error_message = error_message
        self.retry_label = retry_label

    @property
    def media(self):
        return forms.Media(
            css={"all": ["wise_django_widgets/css/ws-base.min.css"]},
            js=["wise_django_widgets/js/ws-tabs.js", "wise_django_widgets/vendor/alpine.min.js"],
        )

    def render(self):
        return render_to_string(self.template_name, {"widget": self})

    def __str__(self):
        return self.render()

    __html__ = __str__
