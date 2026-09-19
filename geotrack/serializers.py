from rest_framework import serializers

from .models import LoginHistory


class LoginHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginHistory
        fields = [
            "id",
            "ip_address",
            "country",
            "country_code",
            "division",
            "district",
            "city",
            "latitude",
            "longitude",
            "user_agent",
            "created_at",
        ]
