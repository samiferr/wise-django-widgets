from django.urls import reverse_lazy
from django.utils.safestring import mark_safe

from wise_django_widgets.navigation import Navigation, NavigationGroup, NavigationLink



def _icon(shapes):
    """A Lucide (lucide.dev) icon in the text colour. Only pass markup written here: it is not escaped."""
    return mark_safe(
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" focusable="false">{shapes}</svg>'
    )


SEARCH = _icon('<path d="m21 21-4.34-4.34"/><circle cx="11" cy="11" r="8"/>')  # search
WIDGETS = _icon('<rect width="7" height="7" x="3" y="3" rx="1"/><rect width="7" height="7" x="14" y="3" rx="1"/><rect width="7" height="7" x="14" y="14" rx="1"/><rect width="7" height="7" x="3" y="14" rx="1"/>')  # layout-grid
SELECT = _icon('<rect width="18" height="18" x="3" y="3" rx="2"/><path d="m16 10-4 4-4-4"/>')  # square-chevron-down
TABLE_SELECT = _icon('<path d="M13 5h8"/><path d="M13 12h8"/><path d="M13 19h8"/><path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/>')  # list-checks
TABLE = _icon('<path d="M12 3v18"/><rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/>')  # table
TABS = _icon('<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2"/><path d="M8 10v4"/><path d="M12 10v2"/><path d="M16 10v6"/>')  # folder-kanban
NAVIGATION = _icon('<path d="M4 5h16"/><path d="M4 12h16"/><path d="M4 19h16"/>')  # menu
PATTERNS = _icon('<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M9 21V9"/>')  # panels-top-left
GUIDES = _icon('<path d="M12 5v16"/><path d="M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z"/>')  # book-open
HOME = _icon('<path d="M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"/><path d="M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>')  # house
FOLDER = _icon('<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>')  # folder
FILE = _icon('<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/>')  # file
ARCHIVE = _icon('<rect width="20" height="5" x="2" y="3" rx="1"/><path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8"/><path d="M10 12h4"/>')  # archive
SETTINGS = _icon('<path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"/><circle cx="12" cy="12" r="3"/>')  # settings

navigation = Navigation()
navigation.add(
    NavigationLink("Autocomplete", reverse_lazy("autocomplete-demo"), icon=SEARCH),
    NavigationGroup(
        "Widgets",
        [
            NavigationLink("Autocomplete select", reverse_lazy("autocomplete-select-demo"), icon=SELECT),
            NavigationLink("Table select", reverse_lazy("autocomplete-table-select-demo"), icon=TABLE_SELECT),
            NavigationLink("Datatable", reverse_lazy("datatable-demo"), icon=TABLE),
            NavigationLink("Navigation", reverse_lazy("navigation-demo"), icon=NAVIGATION),
            NavigationLink("Tabs", reverse_lazy("tabs-demo"), icon=TABS),
        ],
        icon=WIDGETS,
    ),
    NavigationGroup(
        "Patterns",
        [
            NavigationLink("Simple data page", reverse_lazy("simple-data-page"), icon=TABLE),
            NavigationLink("Parent-child data page", reverse_lazy("parent-child-data-page"), icon=TABS),
        ],
        icon=PATTERNS,
    ),
    NavigationGroup(
        "Guides",
        [
            NavigationLink("Autocomplete usage", reverse_lazy("autocomplete-usage"), icon=SEARCH),
            NavigationLink("Select usage", reverse_lazy("autocomplete-select-usage"), icon=SELECT),
            NavigationLink("Table select usage", reverse_lazy("autocomplete-table-select-usage"), icon=TABLE_SELECT),
            NavigationLink("Datatable usage", reverse_lazy("datatable-usage"), icon=TABLE),
            NavigationLink("Navigation usage", reverse_lazy("navigation-usage"), icon=NAVIGATION),
            NavigationLink("Tabs usage", reverse_lazy("tabs-usage"), icon=TABS),
        ],
        icon=GUIDES,
    ),
)

example_navigation = Navigation(
    [
        NavigationLink("Overview", "#overview", icon=HOME, active=True),
        NavigationGroup(
            "Projects",
            [
                NavigationLink("Current project", "#overview", icon=FILE),
                NavigationLink("Archived", "#overview", icon=ARCHIVE),
            ],
            icon=FOLDER,
        ),
        NavigationLink("Settings", "#overview", icon=SETTINGS),
    ]
)
