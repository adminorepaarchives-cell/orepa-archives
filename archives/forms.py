"""Formulaires utilisés pour le dépôt et le filtrage des documents.

Ils servent à structurer la saisie utilisateur pour le versement de fichiers, la
sélection des bureaux cibles et la recherche de documents dans les archives.
"""
from django import forms
from accounts.models import Bureau
from .models import DocumentArchive

class DocumentVersementForm(forms.ModelForm):
    bureaux_autorises = forms.ModelMultipleChoiceField(
        queryset=Bureau.objects.all(),
        widget=forms.CheckboxSelectMultiple(attrs={
            'class': 'bureau-target-checkbox text-royal-600 rounded border-slate-300',
        }),
        required=False,
        label="Bureaux cibles autorisés à consulter"
    )

    class Meta:
        model = DocumentArchive
        fields = ['titre', 'fichier', 'delai_visibilite', 'est_prive_bureau', 'bureaux_autorises']
        widgets = {
            'titre': forms.TextInput(attrs={
                'class': 'w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal-600 focus:bg-white',
                'placeholder': 'Ex: Contrat de Maintenance Equipements 2026',
            }),
            'fichier': forms.FileInput(attrs={
                'class': 'hidden',
                'id': 'fileInputLocal',
            }),
            'delai_visibilite': forms.Select(attrs={
                'class': 'w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal-600 focus:bg-white',
            }),
            'est_prive_bureau': forms.CheckboxInput(attrs={
                'class': 'text-royal-600 rounded border-slate-300',
            }),
        }


class ArchiveFilterForm(forms.Form):
    DATE_FILTER_CHOICES = (
        ('', 'Toutes les dates'),
        ('TODAY', "Aujourd'hui"),
        ('WEEK', 'Cette semaine'),
        ('MONTH', 'Ce mois-ci'),
    )

    q = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full pl-9 pr-4 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal-600 focus:bg-white',
            'placeholder': 'Rechercher par titre, référence ou auteur...',
        })
    )

    bureau = forms.ModelChoiceField(
        queryset=Bureau.objects.all(),
        required=False,
        empty_label="Tous les bureaux",
        widget=forms.Select(attrs={
            'class': 'px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal-600 focus:bg-white',
        })
    )

    date_filter = forms.ChoiceField(
        choices=DATE_FILTER_CHOICES,
        required=False,
        widget=forms.Select(attrs={
            'class': 'px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-royal-600 focus:bg-white',
        })
    )
