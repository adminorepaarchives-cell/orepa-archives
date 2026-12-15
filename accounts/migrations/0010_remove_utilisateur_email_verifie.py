from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0009_alter_utilisateur_statut_inscription'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='utilisateur',
            name='email_verifie',
        ),
    ]
