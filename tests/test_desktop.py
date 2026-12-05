import tempfile
import unittest
from canivro.desktop import Service


class DesktopServiceTests(unittest.TestCase):
    def test_offline_session_bootstrap_roles_and_pdf(self):
        with tempfile.TemporaryDirectory() as folder:
            svc=Service(folder)
            self.assertTrue(svc.needs_admin())
            with self.assertRaises(ValueError):svc.request("/api/catalog")
            svc.bootstrap("ALI","Desktop-Test-123")
            self.assertFalse(svc.needs_admin())
            with self.assertRaises(ValueError):svc.bootstrap("other","Desktop-Test-123")
            self.assertEqual(svc.request("/api/login",{"username":"ALI","password":"Desktop-Test-123"})["user"]["role"],"admin")
            svc.request("/api/setup",{"kind":"users","username":"stock","password":"Stock-Test-123","role":"stock"})
            self.assertTrue(svc.request("/api/reports/pdf",query={"type":"stock"},binary=True).startswith(b"%PDF"))
            svc.request("/api/logout",{})
            svc.csrf=svc.request("/api/session")["csrf"]
            svc.request("/api/login",{"username":"stock","password":"Stock-Test-123"})
            with self.assertRaises(ValueError):svc.request("/api/admin")
            self.assertIsInstance(svc.request("/api/catalog")["items"],list)
