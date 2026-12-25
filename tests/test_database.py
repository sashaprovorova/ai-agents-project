import shutil
import tempfile
import unittest
from pathlib import Path
from src.database import (DB_PATH, get_order, check_refund, create_refund, issue_certificate)


class TestDatabase(unittest.TestCase):

    def setUp(self):
        self.temp_dir=tempfile.TemporaryDirectory()
        self.db_path=Path(self.temp_dir.name)/"shop.db"
        shutil.copy(DB_PATH, self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_refund_eligibility(self):
        result=check_refund("boris.kovalev@example.com", "A-102", self.db_path)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["amount"], 8900)

    def test_create_refund(self):
        email="boris.kovalev@example.com"
        result=create_refund(email, "A-102", db_path=self.db_path)
        self.assertTrue(result["success"])

        order=get_order(email, "A-102", self.db_path)
        self.assertEqual(order["status"], "refunded")

        repeated=create_refund(email, "A-102", db_path=self.db_path)
        self.assertFalse(repeated["success"])

    def test_unauthorized_refund(self):
        result = create_refund("anna.belova@example.com", "A-102", db_path=self.db_path)
        self.assertFalse(result["success"])

    def test_issue_certificate(self):
        email="anna.belova@example.com"
        result= issue_certificate(email, "A-105", self.db_path)
        self.assertEqual(result["status"], "issued")

        repeated=issue_certificate(email, "A-105", self.db_path)
        self.assertEqual(repeated["status"], "already_issued")

    def test_certificate_insufficient_progress(self):
        result = issue_certificate("boris.kovalev@example.com", "A-102", self.db_path)
        self.assertFalse(result["success"])

if __name__ == "__main__":
    unittest.main()