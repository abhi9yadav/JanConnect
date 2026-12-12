import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeURLError(ValueError):
    """Raised when a URL violates SSRF or domain allowlist policies."""


def is_ip_public(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_outbound_url(
    url: str,
    allowed_domains: list[str],
    resolve_dns: bool = True,
) -> str:
    """Validate URL scheme, allowlisted domain, and public IP resolution (SSRF protection)."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeURLError(f"Disallowed URL scheme: {parsed.scheme!r}")
    hostname = (parsed.hostname or "").lower().strip(".")
    if not hostname:
        raise UnsafeURLError("URL is missing a hostname")

    normalized_allowlist = [d.lower().strip(".") for d in allowed_domains if d.strip()]
    if normalized_allowlist and not any(
        hostname == dom or hostname.endswith(f".{dom}") for dom in normalized_allowlist
    ):
        raise UnsafeURLError(f"Host {hostname!r} is not in allowed domains")

    # Reject literal private/loopback IP hostnames immediately
    try:
        ipaddress.ip_address(hostname)
        if not is_ip_public(hostname):
            raise UnsafeURLError(f"Disallowed non-public literal IP: {hostname}")
        return url
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        except socket.gaierror as exc:
            raise UnsafeURLError(f"DNS resolution failed for {hostname}: {exc}") from exc
        for info in infos:
            addr = info[4][0]
            if not is_ip_public(addr):
                raise UnsafeURLError(f"Resolved IP {addr} for {hostname} is not public")

    return url
