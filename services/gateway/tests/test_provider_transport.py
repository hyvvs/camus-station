"""DNS pinning, metadata refusal and original-host TLS verification."""
import asyncio
import datetime
import ipaddress
from pathlib import Path
import socket
import ssl
import tempfile
import unittest
from unittest.mock import AsyncMock,patch
import httpcore
import httpx
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from provider_transport import allowed_address,ProviderNetwork,ProviderTransport

def answer(ip):return (socket.AF_INET,socket.SOCK_STREAM,6,"",(ip,443))

class PolicyTests(unittest.IsolatedAsyncioTestCase):
    async def test_metadata_reserved_and_tunnels_denied_even_with_local_models(self):
        for ip in ["169.254.169.254","169.254.170.2","100.100.100.200","168.63.129.16","192.0.0.192","fd00:ec2::254","fd00:ec2::23","fd20:ce::254","::ffff:169.254.170.23","0.0.0.0","224.0.0.1","198.18.0.1","2002:7f00:1::1","64:ff9b::7f00:1"]:
            self.assertFalse(allowed_address(ip,True),ip)
        for ip in ["127.0.0.1","172.20.0.5","10.0.0.2","192.168.1.5","::1","fd12::2"]:
            self.assertFalse(allowed_address(ip),ip);self.assertTrue(allowed_address(ip,True),ip)
        self.assertTrue(allowed_address("1.1.1.1"));self.assertTrue(allowed_address("2606:4700:4700::1111"))
    async def test_all_dns_answers_validated_before_any_connection(self):
        resolver=AsyncMock(return_value=[answer("1.1.1.1"),answer("127.0.0.1")])
        with patch("provider_transport.AutoBackend.connect_tcp",new_callable=AsyncMock) as tcp:
            with self.assertRaises(httpcore.ConnectError):await ProviderNetwork(resolver=resolver).connect_tcp("provider.example",443)
            tcp.assert_not_called()
    async def test_connect_uses_validated_numeric_ip_once_without_second_dns(self):
        resolver=AsyncMock(return_value=[answer("1.1.1.1")])
        with patch("provider_transport.AutoBackend.connect_tcp",new_callable=AsyncMock,return_value="stream") as tcp:
            self.assertEqual(await ProviderNetwork(resolver=resolver).connect_tcp("provider.example",443),"stream")
            self.assertEqual(tcp.call_args.args[0],"1.1.1.1");resolver.assert_awaited_once()
    async def test_tls_validates_original_host_after_pinned_tcp_connection(self):
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        subject=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"model.test")])
        now=datetime.datetime.now(datetime.timezone.utc)
        certificate=x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=1)).not_valid_after(now+datetime.timedelta(days=1)).add_extension(x509.SubjectAlternativeName([x509.DNSName("model.test")]),critical=False).sign(key,hashes.SHA256())
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);cert=root/"cert.pem";private=root/"key.pem"
            cert.write_bytes(certificate.public_bytes(serialization.Encoding.PEM));private.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
            server_ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);server_ctx.load_cert_chain(cert,private)
            sni=[];server_ctx.set_servername_callback(lambda sock,name,ctx:sni.append(name))
            async def respond(reader,writer):
                try:
                    await reader.readuntil(b"\r\n\r\n");writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nOK");await writer.drain()
                finally:writer.close();await writer.wait_closed()
            server=await asyncio.start_server(respond,"127.0.0.1",0,ssl=server_ctx)
            port=server.sockets[0].getsockname()[1]
            verify=ssl.create_default_context(cafile=str(cert));resolver=AsyncMock(return_value=[answer("127.0.0.1")])
            try:
                transport=ProviderTransport(local=True,verify=verify);transport._pool._network_backend=ProviderNetwork(local=True,resolver=resolver)
                async with httpx.AsyncClient(transport=transport,trust_env=False) as client:
                    response=await client.get(f"https://model.test:{port}/v1/models");self.assertEqual(response.text,"OK")
                    with self.assertRaises(httpx.ConnectError):await client.get(f"https://wrong.test:{port}/v1/models")
                self.assertIn("model.test",sni);self.assertIn("wrong.test",sni)
            finally:server.close();await server.wait_closed()
