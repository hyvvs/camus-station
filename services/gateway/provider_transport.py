"""Pinned provider connections for the locked HTTPX/httpcore dependency versions.

Resolve once per TCP connect, validate every answer, then connect to its numeric
address. httpcore still uses the original hostname for TLS SNI/certificates.
No ambient proxies or redirects can bypass this address policy.
"""
import asyncio
import ipaddress
import socket
import httpcore
import httpx
from httpcore._backends.auto import AutoBackend


def allowed_address(raw, local=False):
    address=ipaddress.ip_address(raw)
    if isinstance(address,ipaddress.IPv6Address):address=address.ipv4_mapped or address
    if address.is_unspecified or address.is_multicast or address.is_link_local or (address.is_reserved and not (local and address.is_loopback)):
        return False
    never=['0.0.0.0/8','192.0.0.0/24','192.0.2.0/24','198.51.100.0/24','203.0.113.0/24','198.18.0.0/15']
    if any(address.version==ipaddress.ip_network(net).version and address in ipaddress.ip_network(net) for net in never):return False
    if isinstance(address,ipaddress.IPv6Address) and any(address in ipaddress.ip_network(net) for net in ['2002::/16','2001::/32','64:ff9b::/96','64:ff9b:1::/48','::ffff:0:0/96']):
        return False
    if str(address) in {'fd00:ec2::254','fd00:ec2::23','fd20:ce::254','100.100.100.200','168.63.129.16','192.0.0.192'}:
        return False
    return address.is_global or (local and (address.is_loopback or address.is_private or (address.version==4 and address in ipaddress.ip_network("100.64.0.0/10"))))


class ProviderNetwork(AutoBackend):
    def __init__(self,local=False,resolver=None):
        super().__init__();self.local=local;self.resolver=resolver

    async def connect_tcp(self,host,port,timeout=None,local_address=None,socket_options=None):
        try:
            resolver=self.resolver or asyncio.get_running_loop().getaddrinfo
            rows=await asyncio.wait_for(resolver(host,port,type=socket.SOCK_STREAM),timeout=min(timeout or 10,10))
            addresses=list(dict.fromkeys(row[4][0] for row in rows))
            if not addresses or len(addresses)>64 or any(not allowed_address(address,self.local) for address in addresses):
                raise httpcore.ConnectError('This provider address is not allowed')
            deadline=asyncio.get_running_loop().time()+(timeout or 15)
            for address in addresses:
                try:
                    remaining=deadline-asyncio.get_running_loop().time()
                    if remaining<=0:break
                    return await super().connect_tcp(address,port,timeout=remaining,local_address=local_address,socket_options=socket_options)
                except (httpcore.ConnectError,httpcore.ConnectTimeout):
                    pass
            raise httpcore.ConnectError('The provider connection could not be established')
        except (OSError,asyncio.TimeoutError,ValueError):
            raise httpcore.ConnectError('The provider address could not be verified') from None


class ProviderTransport(httpx.AsyncHTTPTransport):
    def __init__(self,local=False,verify=True):
        super().__init__(trust_env=False,retries=0,verify=verify)
        # Deliberately version-locked private seam, before any connection exists.
        # HTTPX 0.29.0/httpcore 1.0.9 are pinned in requirements.lock.
        self._pool._network_backend=ProviderNetwork(local)
