import unittest
import json
from app import app, get_db_connection

class TestNewFeatures(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "newfeatures@example.com"
        self.test_password = "password123"
        self.cleanup()
        self.token = self.create_test_auth()
        self.client_id = self.create_test_client()
        self.case_id = self.create_test_case()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM cases WHERE case_title = 'New Features Test Case';")
            cursor.execute("DELETE FROM clients WHERE full_name = 'New Features Client';")
            cursor.execute("DELETE FROM users WHERE email = %s;", (self.test_email,))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print("Cleanup failed:", e)

    def create_test_auth(self):
        register_payload = {
            "full_name": "New Features Advocate",
            "email": self.test_email,
            "password": self.test_password,
            "role": "Advocate"
        }
        self.app.post('/api/auth/register', data=json.dumps(register_payload), content_type='application/json')
        login_payload = {"email": self.test_email, "password": self.test_password}
        res_login = self.app.post('/api/auth/login', data=json.dumps(login_payload), content_type='application/json')
        return res_login.json["token"]

    def create_test_client(self):
        res = self.app.post('/api/clients', data=json.dumps({"full_name": "New Features Client"}), content_type='application/json', headers={'Authorization': f'Bearer {self.token}'})
        return res.json["client_id"]

    def create_test_case(self):
        payload = {
            "client_id": self.client_id,
            "case_title": "New Features Test Case",
            "court_name": "District High Court"
        }
        res = self.app.post('/api/cases', data=json.dumps(payload), content_type='application/json', headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]


    def test_client_portal_access(self):
        # 1. Get client portal link / token
        res_token = self.app.get(f'/api/clients/{self.client_id}/portal-link',
                                 headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res_token.status_code, 200)
        token = res_token.json["portal_token"]
        self.assertTrue(len(token) > 0)

        # 2. Access client portal using token without auth header
        res_portal = self.app.get(f'/api/client-portal/{token}')
        self.assertEqual(res_portal.status_code, 200)
        portal_data = res_portal.json
        self.assertEqual(portal_data["client"]["full_name"], "New Features Client")
        self.assertEqual(len(portal_data["cases"]), 1)

if __name__ == "__main__":
    unittest.main()
