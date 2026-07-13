from rest_framework import serializers

from .models import Donation, Donor


class DonationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Donation
        fields = ["id", "amount", "donation_date", "service_date"]


class DonorSerializer(serializers.ModelSerializer):
    donations = DonationSerializer(many=True, read_only=True)

    class Meta:
        model = Donor
        fields = [
            "id",
            "uqid",
            "name",
            "email",
            "phone",
            "donation_date",
            "service_date",
            "status",
            "feedback",
            "rating",
            "donations",
        ]
