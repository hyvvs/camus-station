"""Authenticated cross-origin appearance persistence; synthetic fixtures only."""
import unittest
import base64
import json
import sqlite3
from fastapi import HTTPException
from desktop import validate, validate_theme, image_shape, BUILTINS
from fastapi.testclient import TestClient
from desktop import AppearanceStore, DEFAULTS
import test_identity as fixture
from test_identity import AUTHORITY, TUTOR

class AppearanceTests(unittest.TestCase):
    setUp = fixture.IdentityTests.setUp
    csrf = fixture.IdentityTests.csrf
    login = fixture.IdentityTests.login

    def save(self, client, value, revision=0, csrf=True):
        headers = {"Origin": str(client.base_url).rstrip("/")}
        if csrf: headers["X-CSRF-Token"] = self.csrf(client)
        return client.post("/gateway/desktop/appearance", json={"revision": revision, "appearance": value}, headers=headers)

    def test_authenticated_csrf_and_host_bound(self):
        self.assertEqual(self.shell.get("/gateway/desktop").status_code, 401)
        self.login()
        self.assertEqual(self.save(self.shell, DEFAULTS, csrf=False).status_code, 403)
        result = self.save(self.shell, {**DEFAULTS, "blur": 2, "chromeBlur": 0})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["revision"], 1)
        self.assertEqual(self.tutor.get("/gateway/desktop").status_code, 401)
        token, _ = self.app.state.gateway_sessions.issue(TUTOR)
        self.tutor.cookies.set(self.config.session_cookie, token)
        self.assertEqual(self.tutor.get("/gateway/desktop").json()["appearance"]["chromeBlur"], 0)
        # A second application instance sees the same persisted owner record.
        store = AppearanceStore(self.config.state_dir)
        self.assertEqual(store.get(self.config.local_subject)["revision"], 1)
        self.assertEqual(store.get("different-owner")["appearance"], None)

    def test_conflicting_writes_do_not_overwrite(self):
        self.login()
        self.assertEqual(self.save(self.shell, DEFAULTS).status_code, 200)
        self.assertEqual(self.save(self.shell, {**DEFAULTS, "blur": 23}).status_code, 409)
        self.assertEqual(self.shell.get("/gateway/desktop").json()["appearance"]["blur"], 3)

    def test_invalid_or_executable_preferences_rejected(self):
        self.login()
        for value in ({**DEFAULTS, "blur": True}, {**DEFAULTS, "opacity": 101},
                      {**DEFAULTS, "theme": "url(https://invalid/)"}, {**DEFAULTS, "background": "C:/secret"}, {}):
            self.assertEqual(self.save(self.shell, value).status_code, 400)
        token = self.csrf(self.shell)
        response = self.shell.post("/gateway/desktop/appearance", json={"revision":0,"appearance":DEFAULTS},
                                   headers={"Origin": TUTOR, "X-CSRF-Token": token})
        self.assertEqual(response.status_code, 403)

    def post(self, route, value, client=None):
        client=client or self.shell
        return client.post("/gateway/desktop/"+route, json=value,
                           headers={"Origin": str(client.base_url).rstrip("/"), "X-CSRF-Token": self.csrf(client)})

    def test_custom_theme_crud_owner_and_revision(self):
        self.login(); theme={k:BUILTINS[0][k] for k in ("name","mode","colors")}
        created=self.post("themes",{"theme":theme}); self.assertEqual(created.status_code,200)
        saved=created.json(); theme_id=saved["id"]
        self.assertEqual(self.save(self.shell,{**DEFAULTS,"theme":theme_id}).status_code,200)
        self.assertEqual(self.post("themes",{"theme":{**theme,"name":"Renamed"},"id":theme_id,"revision":1}).status_code,200)
        self.assertEqual(self.post("themes",{"theme":theme,"id":theme_id,"revision":1}).status_code,409)
        store=AppearanceStore(self.config.state_dir)
        self.assertEqual(store.context("other-owner")["themes"],[])
        with self.assertRaises(HTTPException) as missing: store.delete_theme("other-owner",theme_id,2)
        self.assertEqual(missing.exception.status_code,404)
        self.assertEqual(store.context(self.config.local_subject)["themes"][0]["name"],"Renamed")
        deleted=self.post("themes/delete",{"id":theme_id,"revision":2})
        self.assertEqual(deleted.status_code,200); self.assertEqual(deleted.json()["appearance"]["theme"],"graphite")
        self.assertEqual(deleted.json()["revision"],2)

    def test_theme_validation_blocks_injection_and_builtin_overwrites(self):
        self.login(); theme={k:BUILTINS[0][k] for k in ("name","mode","colors")}
        for payload in ({"theme":theme,"id":42}, {"theme":theme,"id":"graphite"}, {"theme":theme,"revision":-1},
                        {"theme":{**theme,"colors":{**theme["colors"],"text":"url(https://invalid/)"}}},
                        {"theme":{**theme,"name":"bad\nname"}}):
            self.assertEqual(self.post("themes",payload).status_code,400)
        self.assertEqual(self.save(self.shell,{**DEFAULTS,"theme":"custom-"+"a"*32}).status_code,400)

    def test_legacy_record_reads_defaults_and_old_clients_preserve_new_fields(self):
        self.login(); store=AppearanceStore(self.config.state_dir)
        legacy={k:DEFAULTS[k] for k in __import__('desktop').SCHEMA['required']}
        with store.connect() as db:
            db.execute("INSERT INTO appearance VALUES(?,?,?)",(self.config.local_subject,4,json.dumps(legacy)))
        self.assertEqual(store.get(self.config.local_subject)["appearance"]["background"],"default")
        self.assertEqual(self.save(self.shell,{**DEFAULTS,"editorTheme":"nord","backgroundX":23},4).status_code,200)
        result=self.save(self.shell,{**legacy,"blur":0},5)
        self.assertEqual(result.json()["appearance"]["editorTheme"],"nord")
        self.assertEqual(result.json()["appearance"]["backgroundX"],23)
        self.assertEqual(result.json()["appearance"]["blur"],0)

    def test_private_background_upload_read_delete_and_cancel_selection(self):
        self.login()
        # Valid 1x1 PNG, no executable markup; fixture only.
        image=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        response=self.shell.post("/gateway/desktop/backgrounds",content=image,headers={"Origin":AUTHORITY,"X-CSRF-Token":self.csrf(),"X-File-Name":"wall.png"})
        self.assertEqual(response.status_code,200,response.text); asset=response.json()["id"]
        url="/gateway/desktop/backgrounds/"+asset
        self.assertEqual(self.shell.get(url).content,image)
        self.assertEqual(self.tutor.get(url).status_code,401)
        store=AppearanceStore(self.config.state_dir)
        with self.assertRaises(HTTPException) as missing: store.background("other-owner",asset)
        self.assertEqual(missing.exception.status_code,404)
        # Upload is a saved copy; selecting it is explicit and revisioned.
        self.assertIsNone(store.get(self.config.local_subject)["appearance"])
        self.assertEqual(self.save(self.shell,{**DEFAULTS,"background":asset}).status_code,200)
        deleted=self.post("backgrounds/delete",{"id":asset})
        self.assertEqual(deleted.json()["appearance"]["background"],"none")
        self.assertEqual(self.shell.get(url).status_code,404)
        self.assertFalse(store.asset_path(self.config.local_subject,asset).exists())

    def test_background_rejects_markup_truncation_invalid_crc_and_unknown_assets(self):
        self.login()
        for image in (b'<svg onload="alert(1)"></svg>', b'\x89PNG\r\n\x1a\n', b'RIFF'+bytes(26), b'\xff\xd8\xff'):
            response=self.shell.post("/gateway/desktop/backgrounds",content=image,headers={"Origin":AUTHORITY,"X-CSRF-Token":self.csrf()})
            self.assertEqual(response.status_code,400)
        self.assertEqual(self.save(self.shell,{**DEFAULTS,"background":"a"*32}).status_code,400)
        self.assertEqual(self.shell.get("/gateway/desktop/backgrounds/not-an-id").status_code,404)

    def test_valid_jpeg_and_webp_headers_keep_raster_dimensions(self):
        fixtures=[('image/jpeg', '/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAADAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDkKKKK9E8s/9k='), ('image/webp', 'UklGRjQAAABXRUJQVlA4ICgAAACQAQCdASoCAAMAAUAmJZACdLoAA5gA/vFNr4oBSOHO/3NjnFshgAAA')]
        for mime, encoded in fixtures:
            data=base64.b64decode(encoded)
            self.assertEqual(image_shape(data),(mime,2,3))
            with self.assertRaises(ValueError): image_shape(data[:-4])

    def test_background_allowance_adapts_to_memory_and_storage(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        store=AppearanceStore(self.config.state_dir)
        ample=SimpleNamespace(total=10*1024**3,free=4*1024**3)
        with patch("desktop.shutil.disk_usage",return_value=ample),patch("desktop.available_background_memory",return_value=1024**3):
            limits=store.background_limits();self.assertEqual(limits["maxBytes"],128*1024**2);self.assertEqual(limits["maxPixels"],256000000);self.assertEqual(limits["maxSide"],32768)
        with patch("desktop.shutil.disk_usage",return_value=ample),patch("desktop.available_background_memory",return_value=64*1024**2):self.assertEqual(store.background_limits()["maxBytes"],16*1024**2)
        with patch("desktop.shutil.disk_usage",return_value=SimpleNamespace(total=10*1024**3,free=16*1024**2)):self.assertEqual(store.background_limits()["maxBytes"],0)

    def test_large_original_raster_is_saved_without_resampling(self):
        import struct,zlib
        def chunk(kind,data):return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data)&0xffffffff)
        width,height=10000,5001
        image=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",width,height,1,0,0,0,0))+chunk(b"IDAT",zlib.compress(bytes((width+7)//8+1)*height))+chunk(b"IEND",b"")
        self.assertEqual(image_shape(image),("image/png",width,height))
        store=AppearanceStore(self.config.state_dir);asset=store.add_background("synthetic-large-owner","wall.png",image)
        path,mime=store.background("synthetic-large-owner",asset["id"]);self.assertEqual(path.read_bytes(),image);self.assertEqual((asset["width"],asset["height"]),(width,height));self.assertEqual(mime,"image/png")

    def test_upload_enforces_current_allowance_without_writing_assets(self):
        from unittest.mock import patch
        self.login();before=len(self.shell.get("/gateway/desktop").json()["backgrounds"])
        for allowance,status in [(0,507),(16,413)]:
            with patch.object(AppearanceStore,"background_limits",return_value={"maxBytes":allowance,"maxPixels":256000000,"maxSide":32768}):
                response=self.shell.post("/gateway/desktop/backgrounds",content=bytes(64),headers={"Origin":AUTHORITY,"X-CSRF-Token":self.csrf()});self.assertEqual(response.status_code,status)
        self.assertEqual(len(self.shell.get("/gateway/desktop").json()["backgrounds"]),before)

    def test_png_editor_tail_is_preserved_and_only_served_as_private_raster(self):
        import struct,zlib
        self.login()
        image=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
        original=image+b'<html><script>window.untrustedTail=true</script></html>'
        response=self.shell.post("/gateway/desktop/backgrounds",content=original,headers={"Origin":AUTHORITY,"X-CSRF-Token":self.csrf()})
        self.assertEqual(response.status_code,200,response.text)
        asset=response.json();saved=self.shell.get("/gateway/desktop/backgrounds/"+asset["id"])
        self.assertEqual(saved.content,original);self.assertEqual(saved.headers["content-type"],"image/png")
        self.assertEqual(saved.headers["x-content-type-options"],"nosniff")
        self.assertIn("default-src 'none'",saved.headers["content-security-policy"])
        self.assertEqual(self.tutor.get("/gateway/desktop/backgrounds/"+asset["id"]).status_code,401)
        with self.assertRaises(ValueError):image_shape(image[:-12])
        with self.assertRaises(ValueError):image_shape(image[:-12]+struct.pack(">I",1)+b"IENDx"+struct.pack(">I",zlib.crc32(b"IENDx")))
        damaged=bytearray(image);damaged[-1]^=1
        with self.assertRaises(ValueError):image_shape(bytes(damaged))
