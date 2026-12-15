"""Modèle central de gestion des comptes, bureaux et permissions inter-bureaux.

Ce fichier décrit :
- les bureaux de l'organisation,
- les utilisateurs avec rôle, statut et affectation,
- les autorisations croisées entre bureaux.

C'est le cœur de l'identité métier du système : sans cet arbre de modèles, aucune
connexion, aucune affectation, aucune gestion des permissions n'est possible.
"""
from django.db import models
from django.contrib.auth.models import AbstractUser

from core.validators import validate_uploaded_file


class Bureau(models.Model):
    code = models.CharField(max_length=50, unique=True, verbose_name="Code Bureau")
    nom = models.CharField(max_length=200, verbose_name="Nom du Bureau")

    class Meta:
        verbose_name = "Bureau"
        verbose_name_plural = "Bureaux"
        ordering = ['id']

    def __str__(self):
        return f"{self.code} - {self.nom}"


class Utilisateur(AbstractUser):
    ROLE_CHOICES = (
        ('AGENT', 'Agent de Bureau'),
        ('CHEF', 'Chef de Bureau'),
        ('ADMIN_ARCHIVES', 'Administrateur des Archives'),
    )

    STATUT_INSCRIPTION_CHOICES = (
        ('EN_ATTENTE', 'En attente'),
        ('APPROUVE', 'Approuvé'),
        ('REFUSE', 'Refusé'),
        ('SUSPENDU', 'Suspendu'),
    )

    bureau = models.ForeignKey(
        Bureau,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='utilisateurs',
        verbose_name="Bureau d'affectation (Aucun pour le Super-Admin)"
    )
    role = models.CharField(
        max_length=30,
        choices=ROLE_CHOICES,
        default='AGENT',
        verbose_name="Rôle"
    )
    fonction = models.CharField(
        max_length=150,
        blank=True,
        default='',
        verbose_name="Titre (ex. Ingénieur civil...)"
    )
    date_affectation = models.DateField(
        null=True,
        blank=True,
        verbose_name="Date d'affectation"
    )
    est_approuve = models.BooleanField(
        default=False,
        verbose_name="Compte Approuvé par Admin Archives"
    )
    statut_inscription = models.CharField(
        max_length=20,
        choices=STATUT_INSCRIPTION_CHOICES,
        default='EN_ATTENTE',
        verbose_name="Statut de l'inscription"
    )
    email_verifie = models.BooleanField(
        default=False,
        verbose_name="Adresse courriel vérifiée"
    )
    telephone = models.CharField(
        max_length=20,
        blank=True,
        default='',
        verbose_name="Téléphone"
    )
    fiche_pdf = models.FileField(
        upload_to='fiches_inscription/',
        null=True,
        blank=True,
        validators=[validate_uploaded_file],
        verbose_name="Fiche d'inscription PDF Officielle"
    )
    signature_user_b64 = models.TextField(
        blank=True,
        default='',
        verbose_name="Signature du demandeur"
    )
    est_coordonnateur = models.BooleanField(
        default=False,
        verbose_name="Coordonnateur de la Cellule de Supervision"
    )
    est_compte_test = models.BooleanField(
        default=False,
        verbose_name="Compte de démonstration temporaire",
    )

    class Meta:
        verbose_name = "Utilisateur"
        verbose_name_plural = "Utilisateurs"

    def __str__(self):
        full_name = self.get_full_name()
        name_str = full_name if full_name else self.username
        if self.est_coordonnateur and self.bureau and self.bureau.code == 'CELL_SUPERV':
            title_str = f" - Coordonnateur ({self.fonction})" if self.fonction else " - Coordonnateur"
        else:
            title_str = f" - {self.fonction}" if self.fonction else ""
        bureau_str = self.bureau.nom if self.bureau else "Administration Générale (Super-Admin)"
        return f"{name_str}{title_str} ({bureau_str})"

    @property
    def is_admin_archives(self):
        return self.role == 'ADMIN_ARCHIVES' or self.is_superuser

    @property
    def is_coordonnateur_supervision(self):
        return bool(self.est_coordonnateur and self.bureau and self.bureau.code == 'CELL_SUPERV')


class PermissionBureau(models.Model):
    bureau_source = models.ForeignKey(
        Bureau,
        on_delete=models.CASCADE,
        related_name='permissions_donnees',
        verbose_name="Bureau propriétaire des archives"
    )
    bureau_beneficiaire = models.ForeignKey(
        Bureau,
        on_delete=models.CASCADE,
        related_name='permissions_recues',
        verbose_name="Bureau bénéficiaire autorisé"
    )
    date_accord = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Date d'octroi de l'accès"
    )

    class Meta:
        verbose_name = "Autorisation Inter-Bureau"
        verbose_name_plural = "Autorisations Inter-Bureaux"
        unique_together = ('bureau_source', 'bureau_beneficiaire')
        ordering = ['-date_accord']

    def __str__(self):
        return f"{self.bureau_beneficiaire.code} peut lire -> {self.bureau_source.code}"
