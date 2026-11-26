from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


class RoverTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["username"] = user.username
        token["is_staff"] = user.is_staff
        token["is_superuser"] = user.is_superuser
        token["groups"] = list(
            user.groups.values_list("name", flat=True)
        )
        return token
