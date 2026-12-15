from django.db import migrations, models


def populate_document_sizes(apps, schema_editor):
    DocumentArchive = apps.get_model('archives', 'DocumentArchive')
    database = schema_editor.connection.alias
    for document in DocumentArchive.objects.using(database).all().iterator():
        if document.fichier and document.fichier.name:
            try:
                size = document.fichier.size
            except (OSError, ValueError):
                size = 0
        else:
            size = len((document.contenu_texte or '').encode('utf-8'))
        DocumentArchive.objects.using(database).filter(pk=document.pk).update(taille_octets=size)


class Migration(migrations.Migration):

    dependencies = [
        ('archives', '0011_protect_signature_task_assigner'),
    ]

    operations = [
        migrations.AddField(
            model_name='documentarchive',
            name='taille_octets',
            field=models.PositiveBigIntegerField(default=0, editable=False),
        ),
        migrations.RunPython(populate_document_sizes, migrations.RunPython.noop),
    ]