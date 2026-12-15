from django.db import migrations, models


def verifier_comptes_existants(apps, schema_editor):
    Utilisateur = apps.get_model('accounts', 'Utilisateur')
    Utilisateur.objects.filter(
        models.Q(est_approuve=True)
        | models.Q(is_superuser=True)
        | models.Q(role='ADMIN_ARCHIVES')
    ).update(email_verifie=True)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0010_remove_utilisateur_email_verifie'),
    ]

    operations = [
        migrations.AddField(
            model_name='utilisateur',
            name='email_verifie',
            field=models.BooleanField(default=False, verbose_name='Adresse courriel vérifiée'),
        ),
        migrations.RunPython(verifier_comptes_existants, migrations.RunPython.noop),
    ]