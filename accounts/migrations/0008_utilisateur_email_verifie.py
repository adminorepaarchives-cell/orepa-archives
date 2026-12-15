from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0007_utilisateur_est_coordonnateur_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='utilisateur',
            name='email_verifie',
            field=models.BooleanField(
                default=True,
                help_text='Une nouvelle inscription doit confirmer la possession de son adresse courriel.',
                verbose_name='Adresse courriel vérifiée',
            ),
        ),
    ]
