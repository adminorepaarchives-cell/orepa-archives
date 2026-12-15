"""Formulaires Django utilisés pour l'inscription et la connexion des utilisateurs.

Les formulaires de cette application servent à :
- créer un compte utilisateur avec validation des champs,
- empêcher les doublons d'email et les dates invalides,
- authentifier un agent via email ou identifiant.

La logique de validation est volontairement stricte pour éviter les erreurs de données,
les comptes fantaisistes et les saisies incohérentes sur un système de gestion documentée.
"""
import re
from datetime import date, timedelta
from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.forms import SetPasswordForm
from django.utils import timezone
from .models import Utilisateur, Bureau
from .captcha import verify_recaptcha
from .client_ip import get_client_ip

class RegistrationForm(forms.ModelForm):
    email = forms.EmailField(
        validators=[EmailValidator(message="Saisissez une adresse courriel valide, par exemple nom@organisation.org.")],
        widget=forms.EmailInput(attrs={
            'class': 'w-full pl-9 pr-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
            'placeholder': 'nom@organisation.org',
            'autocomplete': 'email',
            'inputmode': 'email',
        }),
        label="Adresse courriel professionnelle",
        required=True,
        help_text="Utilisez une adresse courriel valide à laquelle vous avez accès.",
    )

    fonction = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
            'placeholder': 'ex. Ingénieur civil',
        }),
        label="Titre",
        required=True,
        help_text="ex. Avocate, Assistante, Ingénieur civil,..."
    )

    code_acces = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
            'placeholder': '••••••••',
        }),
        label="Code d'accès",
        required=True
    )
    
    bureau = forms.ModelChoiceField(
        queryset=Bureau.objects.all(),
        empty_label="Sélectionner un bureau...",
        widget=forms.Select(attrs={
            'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
        }),
        label="Bureau d'affectation",
        required=True
    )

    date_affectation = forms.DateField(
        widget=forms.DateInput(attrs={
            'type': 'date',
            'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
        }),
        label="Date d'affectation",
        required=True
    )

    est_coordonnateur = forms.BooleanField(
        required=False,
        label="Coordonnateur de la Cellule de Supervision",
        widget=forms.CheckboxInput(attrs={
            'class': 'h-4 w-4 text-blue-900 focus:ring-blue-900 border-slate-300 rounded cursor-pointer',
            'id': 'id_est_coordonnateur',
        })
    )

    class Meta:
        model = Utilisateur
        fields = ['last_name', 'first_name', 'email', 'fonction', 'bureau', 'date_affectation', 'est_coordonnateur']
        widgets = {
            'last_name': forms.TextInput(attrs={
                'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
                'placeholder': 'Nom',
            }),
            'first_name': forms.TextInput(attrs={
                'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
                'placeholder': 'Prénoms',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
                'placeholder': 'nom.prenom@gmail.com',
            }),
        }

    def clean_last_name(self):
        last_name = self.cleaned_data.get('last_name', '').strip()
        if not re.search(r'[a-zA-Zà-ÿÀ-Ÿ]', last_name):
            raise ValidationError("Le nom ne peut pas être uniquement composé de chiffres ou de symboles.")
        return last_name

    def clean_first_name(self):
        first_name = self.cleaned_data.get('first_name', '').strip()
        if not re.search(r'[a-zA-Zà-ÿÀ-Ÿ]', first_name):
            raise ValidationError("Le prénom ne peut pas être uniquement composé de chiffres ou de symboles.")
        return first_name

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip().lower()
        # Réappliquer la validation après normalisation évite qu'une valeur
        # altérée par des espaces soit enregistrée comme une adresse distincte.
        EmailValidator(message="Saisissez une adresse courriel valide, par exemple nom@organisation.org.")(email)
        if Utilisateur.objects.filter(email__iexact=email).exists():
            raise ValidationError("Cet email est déjà enregistré pour un utilisateur.")
        return email

    def clean_code_acces(self):
        code_acces = self.cleaned_data.get('code_acces')
        validate_password(code_acces, self.instance)
        return code_acces

    def clean_date_affectation(self):
        date_aff = self.cleaned_data.get('date_affectation')
        if date_aff:
            today = timezone.now().date()
            if date_aff > today:
                raise ValidationError("La date d'affectation ne peut pas être dans le futur.")
            limit_past = today.replace(year=today.year - 70)
            if date_aff < limit_past:
                raise ValidationError("La date d'affectation ne peut pas dépasser 70 ans dans le passé.")
        return date_aff

    def clean(self):
        cleaned_data = super().clean()
        bureau = cleaned_data.get('bureau')
        est_coordonnateur = cleaned_data.get('est_coordonnateur')

        if est_coordonnateur:
            if not bureau or bureau.code != 'CELL_SUPERV':
                self.add_error('est_coordonnateur', "L'option de coordonnateur est exclusivement réservée à la Cellule de Supervision.")
            else:
                existing_coord = Utilisateur.objects.filter(
                    bureau__code='CELL_SUPERV',
                    est_coordonnateur=True
                ).exclude(statut_inscription='REFUSE')
                if self.instance and self.instance.pk:
                    existing_coord = existing_coord.exclude(pk=self.instance.pk)
                if existing_coord.exists():
                    self.add_error('est_coordonnateur', "Un coordonnateur est déjà enregistré pour la Cellule de Supervision. Il ne peut pas y avoir 2 coordonnateurs.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.est_coordonnateur = self.cleaned_data.get('est_coordonnateur', False)
        if not user.username:
            user.username = self.cleaned_data.get('email')
        if commit:
            user.save()
        return user


class CustomLoginForm(forms.Form):
    username_or_email = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
            'placeholder': 'nom.prenom@gmail.com ou identifiant',
        }),
        label="Email ou Identifiant",
        required=True
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-3 py-2.5 text-xs bg-slate-100/70 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-900 focus:bg-white',
            'placeholder': '••••••••',
        }),
        label="Code d'accès / Mot de passe",
        required=True
    )
    remember_me = forms.BooleanField(required=False, label="Se souvenir de moi")


class AccountRecoveryRequestForm(forms.Form):
    email = forms.EmailField(
        label="Adresse courriel",
        widget=forms.EmailInput(attrs={
            'autocomplete': 'email',
            'class': 'w-full px-3 py-2.5 text-sm bg-slate-100 border border-slate-200 rounded-lg',
        }),
    )

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        super().__init__(*args, **kwargs)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        token = self.data.get('g-recaptcha-response', '')
        remote_ip = get_client_ip(self.request) if self.request else None
        if not verify_recaptcha(token, remote_ip):
            raise ValidationError("Veuillez confirmer le reCAPTCHA avant de continuer.")
        return email


class AccountRecoverySetPasswordForm(SetPasswordForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({
                'class': 'w-full px-3 py-2.5 text-sm bg-slate-100 border border-slate-200 rounded-lg',
                'autocomplete': 'new-password',
            })
