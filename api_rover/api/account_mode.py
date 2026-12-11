from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


class AccountModeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        username = request.user.get_username()
        return Response(
            {
                "username": username,
                "demo_mode": username == "tcc26",
            }
        )
