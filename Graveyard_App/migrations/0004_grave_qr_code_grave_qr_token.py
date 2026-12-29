
import uuid

from django.db import migrations, models


def generate_qr_tokens(apps, schema_editor):
    Grave = apps.get_model('Graveyard_App', 'Grave')

    for grave in Grave.objects.all().iterator():
        grave.qr_token = uuid.uuid4()
        grave.save(update_fields=['qr_token'])


class Migration(migrations.Migration):

    dependencies = [
        (
            'Graveyard_App',
            '0003_burialrecord_fee_grave_price_per_year_and_more'
        ),
    ]

    operations = [
        migrations.AddField(
            model_name='grave',
            name='qr_code',
            field=models.ImageField(
                blank=True,
                null=True,
                upload_to='grave_qr_codes/'
            ),
        ),

        migrations.AddField(
            model_name='grave',
            name='qr_token',
            field=models.UUIDField(
                null=True,
                blank=True,
                editable=False
            ),
        ),

        migrations.RunPython(
            generate_qr_tokens,
            migrations.RunPython.noop
        ),

        migrations.AlterField(
            model_name='grave',
            name='qr_token',
            field=models.UUIDField(
                default=uuid.uuid4,
                unique=True,
                editable=False
            ),
        ),
    ]
