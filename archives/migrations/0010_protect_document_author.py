import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('archives', '0009_documentsignaturetask_circuit_code'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='documentarchive',
            name='auteur',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='documents_crees',
                to=settings.AUTH_USER_MODEL,
                verbose_name='Auteur / Émetteur',
            ),
        ),
    ]