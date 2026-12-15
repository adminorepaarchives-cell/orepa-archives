import ipaddress

from django.conf import settings


def get_client_ip(request):
    remote_addr = request.META.get('REMOTE_ADDR', '')
    try:
        remote_ip = ipaddress.ip_address(remote_addr)
    except ValueError:
        return remote_addr or 'unknown'

    trusted_proxies = (
        ipaddress.ip_network(value)
        for value in settings.OREPA_TRUSTED_PROXY_CIDRS
    )
    if any(remote_ip in network for network in trusted_proxies):
        forwarded_ip = request.META.get('HTTP_CF_CONNECTING_IP', '').strip()
        try:
            return str(ipaddress.ip_address(forwarded_ip))
        except ValueError:
            pass
    return str(remote_ip)
