from django.templatetags.static import static
from rest_framework import generics, serializers
from rest_framework.filters import SearchFilter

from wise_django_widgets.pagination import AutocompletePagination

from .models import Country


class CountrySerializer(serializers.ModelSerializer):
    label = serializers.CharField(source="name", read_only=True)
    flag_url = serializers.SerializerMethodField()

    class Meta:
        model = Country
        fields = ("id", "label", "code", "region", "flag_url")

    def get_flag_url(self, country):
        return static(f"demo/flags/{country.code.lower()}.png")


class CountrySuggestions(generics.ListAPIView):
    queryset = Country.objects.order_by("name", "id")
    serializer_class = CountrySerializer
    pagination_class = AutocompletePagination
    filter_backends = [SearchFilter]
    search_fields = ["name", "code", "region"]


class CountrySuggestionDetail(generics.RetrieveAPIView):
    queryset = Country.objects.all()
    serializer_class = CountrySerializer
