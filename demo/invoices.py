"""The parent-child data page pattern: invoices, each with its own table of lines.

The line table never receives an invoice from the browser. Its rows and its create, edit and delete
views are all nested under the invoice's URL, so a line cannot be read or changed through another one.
"""
from decimal import Decimal

from django import forms
from django.db.models import Count, DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, TemplateView, UpdateView
from rest_framework import generics, serializers
from rest_framework.filters import SearchFilter

from wise_django_widgets.navigation import NavigationMixin, breadcrumbs
from wise_django_widgets.pagination import AutocompletePagination
from wise_django_widgets.tabs import Tab, Tabs
from wise_django_widgets.widgets import WSDatatable

from .api import StableCountryOrdering as StableOrdering
from .models import Invoice, InvoiceLine
from .navigation import navigation as demo_navigation


def _money():
    return DecimalField(max_digits=14, decimal_places=2)


def invoice_rows():
    return Invoice.objects.annotate(
        line_count=Count("lines"),
        total=Coalesce(
            Sum(F("lines__quantity") * F("lines__unit_price"), output_field=_money()),
            Value(Decimal("0")), output_field=_money(),
        ),
    )


def line_rows(invoice):
    return invoice.lines.annotate(amount=F("quantity") * F("unit_price"))


# JSON rows


class InvoiceSerializer(serializers.ModelSerializer):
    line_count = serializers.IntegerField(read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = ("id", "number", "customer", "date", "status", "line_count", "total")


class InvoiceLineSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = InvoiceLine
        fields = ("id", "description", "quantity", "unit_price", "amount")


class InvoiceApi(generics.ListAPIView):
    serializer_class = InvoiceSerializer
    pagination_class = AutocompletePagination
    filter_backends = [SearchFilter, StableOrdering]
    search_fields = ["number", "customer"]
    ordering_fields = ["id", "number", "customer", "date", "status", "line_count", "total"]
    ordering = ["-id"]

    def get_queryset(self):
        rows = invoice_rows()
        statuses = self.request.query_params.getlist("status")
        return rows.filter(status__in=statuses) if statuses else rows


class InvoiceLineApi(generics.ListAPIView):
    serializer_class = InvoiceLineSerializer
    pagination_class = AutocompletePagination
    filter_backends = [SearchFilter, StableOrdering]
    search_fields = ["description"]
    ordering_fields = ["id", "description", "quantity", "unit_price", "amount"]
    ordering = ["id"]

    def get_queryset(self):
        invoice = get_object_or_404(Invoice, pk=self.kwargs["pk"])
        return line_rows(invoice)


# Widgets


def _status_filters():
    return [{"key": "status", "label": "Status", "type": "select", "choices": Invoice.Status.values, "multiple": True}]


class InvoiceDatatableForm(forms.Form):
    invoice = forms.CharField(
        required=False,
        widget=WSDatatable(
            api_url=reverse_lazy("invoice-rows"),
            placeholder="Search by number or customer",
            columns=[
                {"key": "id", "label": "ID", "format": "id"},
                ("number", "Number"),
                ("customer", "Customer"),
                ("date", "Date"),
                ("status", "Status"),
                {"key": "line_count", "label": "Lines", "align": "right"},
                {"key": "total", "label": "Total", "align": "right"},
            ],
            ordering="-id",
            filters=_status_filters,
            detail_url=reverse_lazy("invoice-details", args=[0]),
            detail_sidebar_url=reverse_lazy("invoice-sidebar", args=[0]),
            detail_title="Invoice",
            edit_sidebar_url=reverse_lazy("invoice-edit", args=[0]),
            edit_title="Edit invoice",
            delete_sidebar_url=reverse_lazy("invoice-delete", args=[0]),
            delete_title="Delete invoice",
            create_dialog_url=reverse_lazy("invoice-create"),
            create_title="Add invoice",
            create_label="Add invoice",
            created_message="Invoice added",
        ),
    )


def line_datatable(invoice_pk):
    """The child table of one invoice. Built per invoice, because every URL in it names the invoice."""
    return WSDatatable(
        api_url=reverse("invoice-line-rows", args=[invoice_pk]),
        placeholder="Search lines",
        columns=[
            {"key": "id", "label": "ID", "format": "id"},
            ("description", "Description"),
            {"key": "quantity", "label": "Quantity", "align": "right"},
            {"key": "unit_price", "label": "Unit price", "align": "right"},
            {"key": "amount", "label": "Amount", "align": "right"},
        ],
        ordering="id",
        edit_sidebar_url=reverse("invoice-line-edit", args=[invoice_pk, 0]),
        edit_title="Edit line",
        delete_sidebar_url=reverse("invoice-line-delete", args=[invoice_pk, 0]),
        delete_title="Delete line",
        create_dialog_url=reverse("invoice-line-create", args=[invoice_pk]),
        create_title="Add line",
        create_label="Add line",
        created_message="Line added",
        empty_message="No lines yet",
    )


def invoice_tabs(invoice_pk):
    return Tabs(
        [
            Tab("Details", url_name="invoice-tab-details", args=[invoice_pk]),
            Tab("Lines", url_name="invoice-tab-lines", args=[invoice_pk]),
        ],
        name="invoice-tabs",
        label="Invoice",
        # Fetch the details again on each visit, so the total follows changes to the lines.
        cache=False,
    )


def page_media():
    """The scripts of both tables and the tabs, each listed once."""
    return InvoiceDatatableForm().media + invoice_tabs(0).media


# Pages and fragments


def invoice_breadcrumbs(items, invoice):
    """One invoice is not a menu entry, so its trail goes through the list page."""
    return breadcrumbs(items, invoice.number, url=reverse("parent-child-data-page"))


class InvoicePage(NavigationMixin, TemplateView):
    navigation = demo_navigation
    template_name = "demo/parent_child_data_page.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(form=InvoiceDatatableForm(), media=page_media(), **kwargs)


class InvoiceRecord(DetailView):
    """The invoice inside the sidebar: a tab bar whose panels load the two fragments below."""

    model = Invoice
    template_name = "demo/invoice_record.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(tabs=invoice_tabs(self.object.pk), **kwargs)


class InvoiceDetails(NavigationMixin, InvoiceRecord):
    """The same tabs as a full page."""

    navigation = demo_navigation
    template_name = "demo/invoice_page.html"

    def get_breadcrumbs(self, items):
        return invoice_breadcrumbs(items, self.object)

    def get_context_data(self, **kwargs):
        return super().get_context_data(media=page_media(), **kwargs)


class InvoiceDetailsTab(DetailView):
    template_name = "demo/invoice_details_tab.html"
    context_object_name = "invoice"

    def get_queryset(self):
        return invoice_rows()


class InvoiceLinesTab(DetailView):
    model = Invoice
    template_name = "demo/invoice_lines_tab.html"

    def get_context_data(self, **kwargs):
        lines = line_datatable(self.object.pk).render("lines", None, attrs={"id": "invoice-lines"})
        return super().get_context_data(lines=lines, **kwargs)


# Create, edit and delete


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ("number", "customer", "date", "status")
        widgets = {
            "number": forms.TextInput(attrs={"autofocus": True, "autocomplete": "off"}),
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }


class InvoiceLineForm(forms.ModelForm):
    class Meta:
        model = InvoiceLine
        fields = ("description", "quantity", "unit_price")
        widgets = {"description": forms.TextInput(attrs={"autofocus": True, "autocomplete": "off"})}


class FragmentSaveMixin:
    """Answer with 204, so the table that opened the form reloads."""

    success_url = reverse_lazy("parent-child-data-page")

    def form_valid(self, form):
        super().form_valid(form)
        return HttpResponse(status=204)


class CreateMixin(FragmentSaveMixin):
    template_name = "demo/invoice_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        response["X-Record-Id"] = self.object.pk
        return response


class InvoiceCreate(CreateMixin, CreateView):
    model = Invoice
    form_class = InvoiceForm


class InvoiceEdit(FragmentSaveMixin, UpdateView):
    model = Invoice
    form_class = InvoiceForm
    template_name = "demo/invoice_form.html"


class InvoiceDelete(FragmentSaveMixin, DeleteView):
    model = Invoice
    template_name = "demo/invoice_delete.html"


class LineMixin:
    """Only the lines of the invoice named in the URL."""

    def get_queryset(self):
        return InvoiceLine.objects.filter(invoice_id=self.kwargs["pk"])


class InvoiceLineCreate(CreateMixin, CreateView):
    model = InvoiceLine
    form_class = InvoiceLineForm

    def form_valid(self, form):
        form.instance.invoice = get_object_or_404(Invoice, pk=self.kwargs["pk"])
        return super().form_valid(form)


class InvoiceLineEdit(LineMixin, FragmentSaveMixin, UpdateView):
    form_class = InvoiceLineForm
    template_name = "demo/invoice_form.html"
    pk_url_kwarg = "line_pk"


class InvoiceLineDelete(LineMixin, FragmentSaveMixin, DeleteView):
    template_name = "demo/invoice_delete.html"
    pk_url_kwarg = "line_pk"
