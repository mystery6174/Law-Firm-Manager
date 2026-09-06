import unittest
import requests
import os
import io

BASE_URL = "http://127.0.0.1:5000"

class TestLegalNotices(unittest.TestCase):
    def setUp(self):
        # Register / login Senior Partner
        self.email = "adityaasonar22@gmail.com"
        self.password = "pw123"
        login_res = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": self.email,
            "password": self.password
        })
        self.assertEqual(login_res.status_code, 200)
        self.token = login_res.json()["token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def test_legal_notices_crud_and_file_upload(self):
        # 1. Create a Legal Notice with document attachment
        dummy_pdf = io.BytesIO(b"%PDF-1.4 Dummy Notice Document Content")
        files = {
            'document': ('sample_legal_notice.pdf', dummy_pdf, 'application/pdf')
        }
        data = {
            'client_name': 'Akshay Chintamani',
            'respondent_name': 'HDFC Bank Ltd.',
            'notice_date': '2026-07-31',
            'tracking_number': 'ED987654321IN'
        }

        res = requests.post(f"{BASE_URL}/api/legal-notices", data=data, files=files, headers=self.headers)
        self.assertEqual(res.status_code, 201)
        notice = res.json()["notice"]
        notice_id = notice["notice_id"]
        self.assertEqual(notice["client_name"], 'Akshay Chintamani')
        self.assertEqual(notice["respondent_name"], 'HDFC Bank Ltd.')
        self.assertEqual(notice["tracking_number"], 'ED987654321IN')

        # 2. Fetch All Legal Notices
        get_res = requests.get(f"{BASE_URL}/api/legal-notices", headers=self.headers)
        self.assertEqual(get_res.status_code, 200)
        notices = get_res.json()
        self.assertTrue(any(n["notice_id"] == notice_id for n in notices))

        # 3. Serve Uploaded File
        doc_filename = notice["document_filename"]
        doc_res = requests.get(f"{BASE_URL}/uploads/{doc_filename}")
        self.assertEqual(doc_res.status_code, 200)

        # 4. Delete Legal Notice
        del_res = requests.delete(f"{BASE_URL}/api/legal-notices/{notice_id}", headers=self.headers)
        self.assertEqual(del_res.status_code, 200)

if __name__ == "__main__":
    unittest.main()
