from datetime import datetime

from django.conf import settings
from django.utils.cache import add_never_cache_headers
from rest_framework import viewsets
from rest_framework.permissions import (
    SAFE_METHODS,
    BasePermission,
    IsAdminUser,
    IsAuthenticated,
)
from django.contrib.auth.models import Group

from api_rover.models import Rover, Telemetria
from api_rover.simulation import (
    SIMULATED_ROVER_IDS,
    generate_simulated_telemetries,
)
from api_rover.api.serializers import (
    EquipeSerializer,
    RoverSerializer,
    TelemetriaSerializer,
)

from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi


class IsAuthenticatedOrStaffWrite(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and (
                request.method in SAFE_METHODS
                or request.user.is_staff
            )
        )


class RoverViewSet(viewsets.ModelViewSet):
    queryset = Rover.objects.all()
    serializer_class = RoverSerializer
    permission_classes = [IsAuthenticatedOrStaffWrite]

    def get_queryset(self):
        user = self.request.user
        if user.is_staff:
            return Rover.objects.all()
        if not user.is_authenticated:
            return Rover.objects.none()
        return Rover.objects.filter(equipe__in=user.groups.all())


class EquipeViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Group.objects.all().order_by('name')
    serializer_class = EquipeSerializer
    permission_classes = [IsAdminUser]


class TelemetriaViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Telemetria.objects.all().order_by('-data_hora')
    serializer_class = TelemetriaSerializer
    permission_classes = [IsAuthenticated]

    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                'rover',
                openapi.IN_QUERY,
                description='ID do Rover para filtrar as telemetrias. Ex: ROVER-01',
                type=openapi.TYPE_STRING,
                required=False
            )
        ]
    )
    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        rover_id = request.query_params.get("rover")

        if (
            not getattr(settings, "ROVER_SIMULATION_ENABLED", False)
            or request.user.username != "Igor"
            or rover_id not in SIMULATED_ROVER_IDS
            or not Rover.objects.filter(pk=rover_id).exists()
        ):
            return response

        simulated = generate_simulated_telemetries(rover_id)
        if isinstance(response.data, dict):
            real_telemetries = response.data.get("results", [])
            response.data["results"] = self._merge_telemetries(
                real_telemetries,
                simulated,
            )
            response.data["count"] = len(response.data["results"])
        else:
            response.data = self._merge_telemetries(
                response.data,
                simulated,
            )

        add_never_cache_headers(response)
        return response

    @staticmethod
    def _merge_telemetries(real_telemetries, simulated_telemetries):
        telemetries = [
            *real_telemetries,
            *simulated_telemetries,
        ]
        return sorted(
            telemetries,
            key=lambda item: datetime.fromisoformat(
                item["data_hora"].replace("Z", "+00:00")
            ),
            reverse=True,
        )

    def get_queryset(self):
        user = self.request.user
        queryset = Telemetria.objects.all().order_by('-data_hora')
        if user.is_staff:
            pass
        elif user.is_authenticated:
            queryset = queryset.filter(rover__equipe__in=user.groups.all())
        else:
            queryset = queryset.none()

        rover_id = self.request.query_params.get('rover')

        if rover_id:
            queryset = queryset.filter(rover_id=rover_id)

        return queryset