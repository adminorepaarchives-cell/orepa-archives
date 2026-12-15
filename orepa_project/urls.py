"""Configuration centralisée des routes du projet.

Ce fichier décrit le parcours complet de l'application : connexion, dashboard,
gestion des documents, espace bureau, administration d'archive et points d'accès
internes. Il sert de carte du système.
"""
from django.urls import path, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles import views as staticfiles_views
from django.shortcuts import render
from core.views import (
    dashboard_view,
    notifications_view,
    journal_audit_view
)
from accounts.views import (
    bureau_admin_view,
    login_view,
    logout_view,
    register_view,
    confirm_registration_view,
    resend_registration_confirmation_view,
    account_recovery_request_view,
    account_recovery_confirm_view,
    choisir_bureau_test_view,
)
from archives.views import (
    archives_list_view,
    apercu_document_view,
    telecharger_document_view,
    supprimer_document_view,
    verser_view,
    mon_bureau_view,
    editer_document_bureau_view,
    supprimer_brouillon_view,
    publier_vers_archivage_view,
    admin_dashboard_view,
    apercu_fiche_inscription_view,
    admin_inscriptions_view,
    admin_diffusion_view,
    admin_matrice_acces_view,
    partager_pour_signature_view,
    signer_document_view,
    signature_page_preview_view,
)

urlpatterns = [
    path('', dashboard_view, name='dashboard'),
    path('dashboard/', dashboard_view, name='dashboard'),
    path('register/', register_view, name='register'),
    path('register/confirm/<uidb64>/<token>/', confirm_registration_view, name='confirm_registration'),
    path('register/resend-confirmation/', resend_registration_confirmation_view, name='resend_registration_confirmation'),
    path('login/', login_view, name='login'),
    path('account/recovery/', account_recovery_request_view, name='account_recovery_request'),
    path('account/recovery/<uidb64>/<token>/', account_recovery_confirm_view, name='account_recovery_confirm'),
    path('compte-test/choisir-bureau/', choisir_bureau_test_view, name='choisir_bureau_test'),
    path('logout/', logout_view, name='logout'),
    path('confidentialite/', lambda request: render(request, 'legal/confidentialite.html'), name='privacy'),
    path('conditions/', lambda request: render(request, 'legal/conditions.html'), name='terms'),
    
    # Module Mes Archives (Fonds Documentaire + Recherche + Téléchargement + Suppression)
    path('archives/', archives_list_view, name='archives_list'),
    path('archives/apercu/<int:doc_id>/', apercu_document_view, name='apercu_document'),
    path('archives/telecharger/<int:doc_id>/', telecharger_document_view, name='telecharger_document'),
    path('archives/supprimer/<int:doc_id>/', supprimer_document_view, name='supprimer_document'),

    # Module de Versement (3 Onglets)
    path('verser/', verser_view, name='verser'),

    # Espace Mon Bureau (Édition en ligne, Brouillons personnels & Modèles)
    path('mon-bureau/', mon_bureau_view, name='mon_bureau'),
    path('mon-bureau/nouveau/', editer_document_bureau_view, name='creer_document_bureau'),
    path('mon-bureau/editer/<int:doc_id>/', editer_document_bureau_view, name='editer_document_bureau'),
    path('mon-bureau/supprimer/<int:doc_id>/', supprimer_brouillon_view, name='supprimer_brouillon'),
    path('mon-bureau/publier/<int:doc_id>/', publier_vers_archivage_view, name='publier_vers_archivage'),
    path('archives/<int:doc_id>/demander-signature/', partager_pour_signature_view, name='partager_pour_signature'),
    path('signature/<int:task_id>/', signer_document_view, name='signer_document'),
    path('signature/<int:task_id>/page/<int:page_number>/', signature_page_preview_view, name='signature_page_preview'),

    # Notifications & Journal d'Audit (Super-Admin uniquement)
    path('notifications/', notifications_view, name='notifications'),
    path('journal-audit/', journal_audit_view, name='journal_audit'),

    # Administration Locale & Paramètres d'Accessibilité
    path('bureau/admin/', bureau_admin_view, name='bureau_admin'),
    path('parametres/', bureau_admin_view, name='parametres'),

    # Espace Confidentiel Super-Admin (ADMIN_ARCHIVES)
    path('archives-admin/', admin_dashboard_view, name='admin_dashboard'),
    path('archives-admin/inscriptions/<int:user_id>/fiche/', apercu_fiche_inscription_view, name='apercu_fiche_inscription'),
    path('archives-admin/inscriptions/', admin_inscriptions_view, name='admin_inscriptions'),
    path('archives-admin/diffusion/', admin_diffusion_view, name='admin_diffusion'),
    path('archives-admin/matrice-acces/', admin_matrice_acces_view, name='admin_matrice_acces'),
    path('admin-archives/', admin_dashboard_view, name='admin_archives'),
]

handler404 = lambda request, exception: render(request, '404.html', status=404)

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
elif settings.ENVIRONMENT == 'development':
    urlpatterns += [
        re_path(r'^static/(?P<path>.*)$', staticfiles_views.serve, {'insecure': True}),
    ]
