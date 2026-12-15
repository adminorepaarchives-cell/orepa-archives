from django.conf import settings


def orepa_contact(_request):
    return {
        'OREPA_CONTACT_EMAIL': settings.OREPA_CONTACT_EMAIL,
        'OREPA_ADDRESS': settings.OREPA_ADDRESS,
    }
"""Context processor injectant les notifications dans tous les templates.

Les templates du projet peuvent ainsi afficher directement le nombre de notifications
non lues sans répéter la logique dans chaque vue.
"""
from archives.models import Notification

def global_notifications_processor(request):
    """
    Context Processor rendant disponible le nombre de notifications non lues 
    pour le bureau de l'utilisateur connecté dans tous les templates.
    """
    if request.user.is_authenticated:
        user_bureau = request.user.bureau
        if request.user.is_admin_archives:
            unread_count = Notification.objects.filter(lu=False).count()
            recent_notifications = Notification.objects.all().order_by('-date_envoi')[:5]
        elif user_bureau:
            unread_count = Notification.objects.filter(
                destinataire_bureau=user_bureau,
                lu=False
            ).count()
            recent_notifications = Notification.objects.filter(
                destinataire_bureau=user_bureau
            ).order_by('-date_envoi')[:5]
        else:
            unread_count = 0
            recent_notifications = []
        
        return {
            'unread_notifications_count': unread_count,
            'recent_notifications': recent_notifications,
            'ANALYTICS_SCRIPT_URL': settings.ANALYTICS_SCRIPT_URL,
            'ANALYTICS_DOMAIN': settings.ANALYTICS_DOMAIN,
        }
    
    return {
        'unread_notifications_count': 0,
        'recent_notifications': [],
        'ANALYTICS_SCRIPT_URL': settings.ANALYTICS_SCRIPT_URL,
        'ANALYTICS_DOMAIN': settings.ANALYTICS_DOMAIN,
    }
