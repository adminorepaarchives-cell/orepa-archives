"""Vues globales du système : dashboard, notifications et journal d'audit.

Ces vues sont la couche d'entrée de l'application pour les écrans transverses. Elles
ne traitent pas la logique de publication de documents en détail, mais centralisent
les informations utiles pour l'utilisateur connecté et la supervision admin.
"""
import os
import shutil
from datetime import timedelta

from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.db.models import Sum
from django.utils import timezone
from archives.models import DocumentArchive, Notification
from accounts.models import Utilisateur, Bureau, PermissionBureau
from accounts.decorators import admin_archives_required
from .models import JournalAudit


def format_storage_human(total_bytes):
    """Convertit une quantité de bytes en texte lisible en français."""
    if total_bytes is None:
        return '0 octets'

    total_bytes = max(0, int(total_bytes))
    units = [
        ('Go', 1024 * 1024 * 1024),
        ('Mo', 1024 * 1024),
        ('Ko', 1024),
        ('octets', 1),
    ]

    for unit_name, unit_size in units:
        if total_bytes >= unit_size:
            value = total_bytes / unit_size
            if unit_name == 'octets':
                return f'{int(value)} octets'
            return f'{value:.1f} {unit_name}'

    return '0 octets'


def get_document_storage_usage():
    """Retourne la taille cumulée sans ouvrir chaque fichier stocké."""
    total_bytes = DocumentArchive.objects.aggregate(total=Sum('taille_octets'))['total'] or 0
    return {
        'total': total_bytes,
        'used': total_bytes,
        'free': 0,
    }


def get_disk_storage_usage():
    """Retourne le stockage réel du disque dur sur lequel les médias sont stockés."""
    media_root = os.path.abspath(str(settings.MEDIA_ROOT))
    try:
        os.makedirs(media_root, exist_ok=True)
    except OSError:
        media_root = os.path.abspath('.')
    usage = shutil.disk_usage(media_root)
    return {
        'total': usage.total,
        'used': usage.used,
        'free': usage.free,
    }


def get_available_storage_for_media():
    """Retourne l'espace libre réel du disque pour les médias."""
    return get_disk_storage_usage()['free']

@login_required
def dashboard_view(request):
    """
    Tableau de Bord principal.
    Bandeau bleu simple et statistiques 100% réelles issues de la base de données.
    """
    user = request.user
    user_bureau = user.bureau

    effectif_total = Utilisateur.objects.filter(est_approuve=True).count()

    if user.is_admin_archives and not user_bureau:
        docs_qs = DocumentArchive.objects.all()
        effectif_bureau = effectif_total
        bureau_nom = "Administration Générale des Archives"
    elif user_bureau:
        perms_recues = PermissionBureau.objects.filter(
            bureau_beneficiaire=user_bureau
        ).values_list('bureau_source_id', flat=True)

        own_bureau_q = Q(
            bureau_emetteur=user_bureau,
            est_prive_bureau=False,
        )
        if not user.est_coordonnateur:
            own_bureau_q &= Q(masquer_pour_meme_bureau=False) | Q(auteur=user)

        docs_qs = DocumentArchive.objects.filter(
            est_prive_bureau=False,
        ).filter(
            own_bureau_q |
            Q(bureau_emetteur_id__in=perms_recues) |
            Q(bureaux_autorises=user_bureau)
        ).distinct()
        visibility_cutoff = timezone.now()
        docs_qs = docs_qs.filter(
            Q(bureau_emetteur=user_bureau)
            | Q(delai_visibilite='IMMEDIAT')
            | Q(delai_visibilite='24H', date_creation__lte=visibility_cutoff - timedelta(hours=24))
            | Q(delai_visibilite='7JOURS', date_creation__lte=visibility_cutoff - timedelta(days=7))
        )

        effectif_bureau = Utilisateur.objects.filter(bureau=user_bureau, est_approuve=True).count()
        bureau_nom = user_bureau.nom
    else:
        docs_qs = DocumentArchive.objects.none()
        effectif_bureau = 1
        bureau_nom = "Non affecté"

    total_documents = docs_qs.count()
    documents_recents = docs_qs.order_by('-date_creation')[:10]

    document_usage = get_document_storage_usage()
    disk_usage = get_disk_storage_usage()

    context = {
        'page_title': 'Tableau de bord',
        'bureau_nom': bureau_nom,
        'user_bureau': user_bureau,
        'total_documents': total_documents,
        'effectif_bureau': effectif_bureau,
        'effectif_total': effectif_total,
        'stockage_str': format_storage_human(document_usage['used']),
        'stockage_documents_str': format_storage_human(document_usage['used']),
        'stockage_documents_total_str': format_storage_human(document_usage['total']),
        'stockage_disque_total_str': format_storage_human(disk_usage['total']),
        'stockage_disque_libre_str': format_storage_human(disk_usage['free']),
        'stockage_disque_utilise_str': format_storage_human(disk_usage['used']),
        'documents_recents': documents_recents,
    }
    return render(request, 'core/dashboard.html', context)


@login_required
def notifications_view(request):
    user = request.user
    user_bureau = user.bureau

    if user.is_admin_archives:
        notification_scope = Notification.objects.all()
    elif user_bureau:
        notification_scope = Notification.objects.filter(destinataire_bureau=user_bureau)
    else:
        notification_scope = Notification.objects.none()

    if request.method == 'POST':
        action = request.POST.get('action')
        notif_id = request.POST.get('notification_id')

        if action == 'marquer_lue' and notif_id:
            notif = get_object_or_404(notification_scope, id=notif_id)
            notif.lu = True
            notif.save()
            messages.success(request, "Notification marquée comme lue.")
        elif action == 'supprimer' and notif_id:
            notif = get_object_or_404(notification_scope, id=notif_id)
            notif.delete()
            messages.warning(request, "Notification supprimée.")
        elif action == 'marquer_toutes_lues':
            notification_scope.filter(lu=False).update(lu=True)
            messages.success(request, "Toutes les notifications ont été marquées comme lues.")
        elif action == 'supprimer_toutes':
            if user.is_admin_archives:
                notification_scope.delete()
                messages.error(request, "Toutes les notifications ont été vidées avec succès.")
            elif user_bureau:
                notification_scope.delete()
                messages.error(request, "Toutes vos notifications de bureau ont été supprimées.")

        return redirect('notifications')

    context = {
        'page_title': 'Notifications',
        'notifications_list': notification_scope.order_by('-date_envoi'),
    }
    return render(request, 'core/notifications.html', context)


@admin_archives_required
def journal_audit_view(request):
    """
    Journal d'Audit et de Traçabilité (POINT 9 : Recherche par date, bureau ou nom de l'agent).
    RÉSERVÉ EXCLUSIVEMENT AU SUPERADMIN (ADMIN_ARCHIVES).
    """
    qs = JournalAudit.objects.all().select_related('utilisateur', 'utilisateur__bureau')

    agent_q = request.GET.get('agent', '').strip()
    bureau_q = request.GET.get('bureau')
    date_q = request.GET.get('date_exacte')

    if agent_q:
        qs = qs.filter(
            Q(utilisateur__first_name__icontains=agent_q) |
            Q(utilisateur__last_name__icontains=agent_q) |
            Q(utilisateur__username__icontains=agent_q) |
            Q(details__icontains=agent_q)
        )

    if bureau_q and bureau_q.isdigit():
        qs = qs.filter(utilisateur__bureau_id=int(bureau_q))

    if date_q:
        try:
            qs = qs.filter(date_action__date=date_q)
        except Exception:
            pass

    qs = qs.order_by('-date_action')[:200]
    bureaux = Bureau.objects.all().order_by('id')

    context = {
        'page_title': "Journal d'Audit Et Traçabilité (Super-Admin)",
        'journal_list': qs,
        'bureaux': bureaux,
        'agent_q': agent_q,
        'bureau_q': bureau_q,
        'date_q': date_q,
    }
    return render(request, 'core/journal_audit.html', context)
