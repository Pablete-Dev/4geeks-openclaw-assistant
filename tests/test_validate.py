#!/usr/bin/env python3
"""Pruebas sintéticas de validación URL, COHORT_ID, ciclos y TMPDIR.
   No requiere conexión a APIs ni credenciales reales.
   Reimplementa la lógica de los skills para verificación estática. """

import sys, os, json, tempfile, unittest
from urllib.parse import urlparse

# === 1. validate_url — lógica extraída de los skills ===
ALLOWED_HOST = "breathecode.herokuapp.com"

def validate_url(url, prefix):
    try:
        p = urlparse(url)
    except:
        return False, "ERROR"
    if p.scheme != "https":
        return False, "ERROR"
    if p.hostname != ALLOWED_HOST:
        return False, "ERROR"
    if p.port is not None and p.port != 443:
        return False, "ERROR"
    if p.username or p.password:
        return False, "ERROR"
    if not p.path.startswith(prefix):
        return False, "ERROR"
    return True, "OK"

# === 2. COHORT_ID validation ===
def validate_cohort_id(val):
    if not val:
        return False
    if val == "0":
        return False
    if not val.isdigit():
        return False
    return True

# === 3. Cycle detection ===
def check_cycle(url, seen_file):
    if not url:
        return False
    with open(seen_file) as f:
        seen = set(line.strip() for line in f)
    return url in seen
# ============================ TESTS ============================

class TestValidateURL(unittest.TestCase):
    """validate_url() — sys.argv + Python estático (sin expansión shell)"""

    def test_valid_url(self):
        ok, msg = validate_url(
            "https://breathecode.herokuapp.com/v1/assignment/user/me/task?task_type=PROJECT&cohort=1809&limit=50&offset=0",
            "/v1/assignment/user/me/task"
        )
        self.assertTrue(ok)

    def test_http_rejected(self):
        ok, _ = validate_url(
            "http://breathecode.herokuapp.com/v1/assignment/user/me/task",
            "/v1/assignment/user/me/task"
        )
        self.assertFalse(ok)

    def test_wrong_host(self):
        ok, _ = validate_url(
            "https://evil.com/v1/assignment/user/me/task",
            "/v1/assignment/user/me/task"
        )
        self.assertFalse(ok)

    def test_ip_rejected(self):
        ok, _ = validate_url(
            "https://10.0.0.1/v1/assignment/user/me/task",
            "/v1/assignment/user/me/task"
        )
        self.assertFalse(ok)

    def test_non_443_port(self):
        ok, _ = validate_url(
            "https://breathecode.herokuapp.com:8443/v1/assignment/user/me/task",
            "/v1/assignment/user/me/task"
        )
        self.assertFalse(ok)

    def test_credentials_in_url(self):
        ok, _ = validate_url(
            "https://user:pass@breathecode.herokuapp.com/v1/assignment/user/me/task",
            "/v1/assignment/user/me/task"
        )
        self.assertFalse(ok)

    def test_wrong_path(self):
        ok, _ = validate_url(
            "https://breathecode.herokuapp.com/v1/evil/path",
            "/v1/assignment/user/me/task"
        )
        self.assertFalse(ok)

    def test_malformed_url(self):
        ok, _ = validate_url("not-a-url", "/v1/assignment/user/me/task")
        self.assertFalse(ok)

    def test_single_quote_in_url(self):
        """Comilla simple en COHORT_ID — antes vulnerable a inyección shell"""
        ok, _ = validate_url(
            "https://breathecode.herokuapp.com/v1/assignment/user/me/task?cohort=1809'",
            "/v1/assignment/user/me/task"
        )
        self.assertTrue(ok)

    def test_empty_url(self):
        ok, _ = validate_url("", "/v1/assignment/user/me/task")
        self.assertFalse(ok)
class TestCohortID(unittest.TestCase):
    """Validación de COHORT_ID como entero positivo"""

    def test_valid_default(self):
        self.assertTrue(validate_cohort_id("1809"))

    def test_valid_other(self):
        self.assertTrue(validate_cohort_id("12345"))

    def test_empty(self):
        self.assertFalse(validate_cohort_id(""))

    def test_zero(self):
        self.assertFalse(validate_cohort_id("0"))

    def test_negative(self):
        self.assertFalse(validate_cohort_id("-1"))

    def test_alpha(self):
        self.assertFalse(validate_cohort_id("abc"))

    def test_alphanumeric(self):
        self.assertFalse(validate_cohort_id("1809abc"))


class TestCycleDetection(unittest.TestCase):
    """Ciclos no consecutivos: A → B → C → A"""

    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".txt")
        self.path = self.tmp.name
        self.tmp.close()

    def tearDown(self):
        if os.path.exists(self.path):
            os.unlink(self.path)

    def test_no_cycle_first_url(self):
        self.assertFalse(check_cycle("https://a.com/page1", self.path))

    def test_no_cycle_distinct(self):
        with open(self.path, "w") as f:
            f.write("https://a.com/page1\nhttps://a.com/page2\n")
        self.assertFalse(check_cycle("https://a.com/page3", self.path))

    def test_cycle_non_consecutive(self):
        """A → B → C → A"""
        with open(self.path, "w") as f:
            f.write("https://a.com/page1\nhttps://a.com/page2\nhttps://a.com/page3\n")
        self.assertTrue(check_cycle("https://a.com/page1", self.path))

    def test_cycle_consecutive(self):
        """A → A (caso que el código original ya cubría)"""
        with open(self.path, "w") as f:
            f.write("https://a.com/page1\n")
        self.assertTrue(check_cycle("https://a.com/page1", self.path))

    def test_empty_url_never_cycle(self):
        with open(self.path, "w") as f:
            f.write("https://a.com/page1\n")
        self.assertFalse(check_cycle("", self.path))

    def test_cycle_with_query_string(self):
        url = "https://breathecode.herokuapp.com/v1/assignment/user/me/task?task_type=PROJECT&cohort=1809&limit=50&offset=100"
        with open(self.path, "w") as f:
            f.write(url + "\n")
        self.assertTrue(check_cycle(url, self.path))
class TestTMPDIR(unittest.TestCase):
    """Validación de TMPDIR (projects skill)"""

    def test_tmpdir_valid(self):
        d = tempfile.mkdtemp()
        try:
            self.assertTrue(os.path.isdir(d))
        finally:
            os.rmdir(d)

    def test_tmpdir_empty(self):
        self.assertFalse(os.path.isdir(""))

    def test_tmpdir_nonexistent(self):
        self.assertFalse(os.path.isdir("/nonexistent/path"))

    def test_tmpdir_is_file_not_dir(self):
        f = tempfile.NamedTemporaryFile(delete=False)
        path = f.name
        f.close()
        try:
            self.assertFalse(os.path.isdir(path))
        finally:
            os.unlink(path)


if __name__ == "__main__":
    unittest.main(verbosity=2)