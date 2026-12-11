from django.contrib import admin

from api_rover.models import Rover


@admin.register(Rover)
class RoverAdmin(admin.ModelAdmin):
    list_display = ("id_rover", "nome", "equipe", "bateria", "ultima_conexao")
    list_filter = ("equipe",)
    search_fields = ("id_rover", "nome")
