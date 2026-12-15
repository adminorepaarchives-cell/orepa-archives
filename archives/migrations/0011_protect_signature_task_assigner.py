import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('archives', '0010_protect_document_author'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name='documentsignaturetask',
            name='assigne_par',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='signature_tasks_creees',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]