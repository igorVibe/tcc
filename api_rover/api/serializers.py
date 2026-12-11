from rest_framework import serializers
from django.contrib.auth.models import Group

from api_rover.models import Rover, Telemetria

class RoverSerializer(serializers.ModelSerializer):
    equipe = serializers.PrimaryKeyRelatedField(
        queryset=Group.objects.all(),
        required=True,
    )

    class Meta:
        model = Rover
        fields = '__all__'

class EquipeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = ('id', 'name')

class TelemetriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Telemetria
        fields = '__all__'