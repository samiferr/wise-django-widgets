from dataclasses import dataclass, field, replace
from urllib.parse import urlsplit

from django.urls import reverse


def _normalize_path(url):
    path = urlsplit(str(url)).path
    if path != "/":
        path = path.rstrip("/")
    return path


def _has_permissions(request, permissions):
    if not permissions:
        return True
    if callable(permissions):
        return bool(permissions(request))
    if isinstance(permissions, str):
        permissions = (permissions,)
    user = getattr(request, "user", None)
    if user is None:
        return False
    if hasattr(user, "has_perms"):
        return user.has_perms(permissions)
    if hasattr(user, "has_perm"):
        return all(user.has_perm(permission) for permission in permissions)
    return False


@dataclass(frozen=True)
class NavigationItem:
    """A resolved navigation entry ready for template rendering."""

    label: str
    url: str = ""
    icon: str = ""
    active: bool = False
    css_class: str = ""
    metadata: dict = field(default_factory=dict)
    children: tuple = ()
    is_group: bool = False

    @property
    def is_link(self):
        return not self.is_group

    @property
    def has_children(self):
        return bool(self.children)


@dataclass(frozen=True)
class Breadcrumb:
    """One step of the trail to a page. A step without a URL, such as a group, is plain text."""

    label: str
    url: str = ""
    current: bool = False


def _trail(items, matches):
    for item in items:
        # A view may put its own objects in the context. They are not part of any trail.
        if not isinstance(item, NavigationItem):
            continue
        if item.is_group:
            rest = _trail(item.children, matches)
            if rest:
                return (item, *rest)
        elif matches(item):
            return (item,)
    return ()


def breadcrumbs(items, *extra, url=None):
    """The trail through resolved ``items``, ready to render.

    It leads to the active link, or to the link with ``url`` when the page itself is not in the menu.
    Add the steps below that link as ``extra``: labels, or ``Breadcrumb`` objects for linked ones.
    The last step is marked as the current page.
    """
    if url is None:
        trail = _trail(items, lambda item: item.active)
    else:
        trail = _trail(items, lambda item: _normalize_path(item.url) == _normalize_path(url))
    steps = [Breadcrumb(item.label, item.url) for item in trail]
    steps += [step if isinstance(step, Breadcrumb) else Breadcrumb(str(step)) for step in extra]
    if steps:
        steps[-1] = replace(steps[-1], current=True)
    return tuple(steps)


class NavigationNode:
    """Base navigation node with label and optional presentation metadata."""

    def __init__(self, label, *, icon="", permissions=None, active=None, visible=True, css_class="", metadata=None):
        self.label = label
        self.icon = icon or ""
        self.permissions = permissions
        self.active = active
        self.visible = visible
        self.css_class = css_class or ""
        self.metadata = dict(metadata or {})

    def is_visible(self, request):
        visible = self.visible(request) if callable(self.visible) else self.visible
        if not visible:
            return False
        return _has_permissions(request, self.permissions)

    def is_active(self, request, url=""):
        if callable(self.active):
            return bool(self.active(request))
        if self.active is not None:
            return bool(self.active)
        if request is None or not url:
            return False
        parts = urlsplit(str(url))
        if parts.scheme or parts.netloc:
            return False
        return _normalize_path(url) == _normalize_path(request.path)

    def resolve(self, request=None):
        raise NotImplementedError


class NavigationLink(NavigationNode):
    """A navigation node that points to a URL or a named Django route."""

    def __init__(self, label, url=None, *, url_name=None, args=(), kwargs=None, **options):
        if url is not None and url_name is not None:
            raise ValueError("Provide either url or url_name, not both.")
        if url is None and url_name is None:
            raise ValueError("Provide either url or url_name.")
        super().__init__(label, **options)
        self.url = url
        self.url_name = url_name
        self.args = tuple(args or ())
        self.kwargs = dict(kwargs or {})

    def resolve_url(self, request=None):
        if self.url_name is not None:
            return reverse(self.url_name, args=self.args, kwargs=self.kwargs)
        return str(self.url)

    def resolve(self, request=None):
        if not self.is_visible(request):
            return None
        url = self.resolve_url(request)
        return NavigationItem(
            label=self.label,
            url=url,
            icon=self.icon,
            active=self.is_active(request, url),
            css_class=self.css_class,
            metadata=dict(self.metadata),
        )


class NavigationGroup(NavigationNode):
    """A navigation node that groups child links and nested groups."""

    def __init__(self, label, children=None, **options):
        super().__init__(label, **options)
        self.children = []
        if children is not None:
            if isinstance(children, NavigationNode):
                children = (children,)
            self.add(*children)

    def add(self, *nodes):
        for node in nodes:
            if not isinstance(node, NavigationNode):
                raise TypeError("Navigation groups accept navigation nodes.")
            self.children.append(node)
        return self

    def register(self, *nodes):
        return self.add(*nodes)

    def link(self, label, url=None, **options):
        link = NavigationLink(label, url, **options)
        self.add(link)
        return link

    def group(self, label, children=None, **options):
        group = NavigationGroup(label, children, **options)
        self.add(group)
        return group

    def remove(self, node):
        self.children.remove(node)
        return self

    def resolve(self, request=None):
        if not self.is_visible(request):
            return None
        children = tuple(
            child for child in (node.resolve(request) for node in tuple(self.children)) if child is not None
        )
        if not children:
            return None
        active = self.is_active(request)
        if self.active is None and any(child.active for child in children):
            active = True
        return NavigationItem(
            label=self.label,
            icon=self.icon,
            active=active,
            css_class=self.css_class,
            metadata=dict(self.metadata),
            children=children,
            is_group=True,
        )


class Navigation:
    """The shared navigation tree that resolves into renderable items per request."""

    def __init__(self, nodes=None):
        self.nodes = []
        if nodes is not None:
            if isinstance(nodes, NavigationNode):
                nodes = (nodes,)
            self.add(*nodes)

    def add(self, *nodes):
        for node in nodes:
            if not isinstance(node, NavigationNode):
                raise TypeError("Navigation accepts navigation nodes.")
            self.nodes.append(node)
        return self

    def register(self, *nodes):
        return self.add(*nodes)

    def link(self, label, url=None, **options):
        link = NavigationLink(label, url, **options)
        self.add(link)
        return link

    def group(self, label, children=None, **options):
        group = NavigationGroup(label, children, **options)
        self.add(group)
        return group

    def remove(self, node):
        self.nodes.remove(node)
        return self

    def clear(self):
        self.nodes.clear()
        return self

    def __iter__(self):
        return iter(self.nodes)

    def __len__(self):
        return len(self.nodes)

    def resolve(self, request=None):
        items = []
        for node in tuple(self.nodes):
            item = node.resolve(request)
            if item is not None:
                items.append(item)
        return tuple(items)


class NavigationMixin:
    """Add the resolved navigation tree to a view's template context."""

    navigation = None
    navigation_context_name = "navigation"
    breadcrumbs_context_name = "breadcrumbs"

    def get_navigation(self):
        return self.navigation

    def get_navigation_context(self):
        navigation = self.get_navigation()
        if navigation is None:
            return ()
        return navigation.resolve(getattr(self, "request", None))

    def get_breadcrumbs(self, items):
        """Override for a page below a menu entry, such as one record."""
        return breadcrumbs(items)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.navigation_context_name not in context:
            context[self.navigation_context_name] = self.get_navigation_context()
        if self.breadcrumbs_context_name not in context:
            context[self.breadcrumbs_context_name] = self.get_breadcrumbs(context[self.navigation_context_name])
        return context
