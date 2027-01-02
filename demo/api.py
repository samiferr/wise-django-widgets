from pathlib import Path

from django.templatetags.static import static
from rest_framework import generics, serializers
from rest_framework.filters import OrderingFilter, SearchFilter

from wise_django_widgets.pagination import AutocompletePagination

from .models import Country


class CountrySerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="name", read_only=True)
    flag_url = serializers.SerializerMethodField()

    class Meta:
        model = Country
        fields = ("id", "label", "name", "code", "region", "flag_url")

    def get_flag_url(self, country):
        asset = f"demo/flags/{country.code.lower()}.png"
        return static(asset) if (Path(__file__).with_name("static") / asset).is_file() else None


class CountrySuggestions(generics.ListAPIView):
    queryset = Country.objects.order_by("name", "id")
    serializer_class = CountrySerializer
    pagination_class = AutocompletePagination
    filter_backends = [SearchFilter]
    search_fields = ["name", "code", "region"]


class CountrySuggestionDetail(generics.RetrieveAPIView):
    queryset = Country.objects.all()
    serializer_class = CountrySerializer


class StableCountryOrdering(OrderingFilter):
    def get_ordering(self, request, queryset, view):
        ordering = super().get_ordering(request, queryset, view)
        return (*ordering, "id")


class CountryRows(CountrySuggestions):
    filter_backends = [SearchFilter, StableCountryOrdering]
    ordering_fields = ["id", "name", "code", "region"]
    ordering = ["-id"]

    def get_queryset(self):
        rows = super().get_queryset()
        regions = self.request.query_params.getlist("region")
        if regions:
            rows = rows.filter(region__in=regions)
        code = self.request.query_params.get("code", "").strip()
        if code:
            rows = rows.filter(code__icontains=code)
        return rows
