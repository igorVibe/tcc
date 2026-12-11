# Generated manually for Rover AgroTech.

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api_rover", "0002_rover_equipe"),
    ]

    operations = [
        migrations.AddField(
            model_name="telemetria",
            name="bateria",
            field=models.FloatField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="telemetria",
            name="estado_solo",
            field=models.CharField(blank=True, max_length=100, null=True),
        ),
        migrations.AddField(
            model_name="telemetria",
            name="chuva",
            field=models.BooleanField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="telemetria",
            name="leitura_chuva",
            field=models.IntegerField(blank=True, null=True),
        ),
    ]
