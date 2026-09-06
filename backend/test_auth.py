import unittest
import json
import psycopg2
from app import app, get_db_connection

class TestAuth(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "testadvocate@example.com"
        self.test_password = "password123"
        self.test_fullname = "Test Advocate"
        self.cleanup()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        # Delete test user and any cascading test records from database
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM users WHERE email = %s;", (self.test_email,))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print("Cleanup failed:", e)

    def test_auth_flow(self):
        # 1. Register test user
        register_payload = {
            "full_name": self.test_fullname,
            "email": self.test_email,
            "password": self.test_password,
            "role": "Advocate",
            "phone": "9876543210"
        }
        res = self.app.post('/api/auth/register', 
                             data=json.dumps(register_payload), 
                             content_type='application/json')
        self.assertEqual(res.status_code, 201)
        self.assertIn("user_id", res.json)

        # 2. Duplicate registration should fail
        res_dup = self.app.post('/api/auth/register', 
                             data=json.dumps(register_payload), 
                             content_type='application/json')
        self.assertEqual(res_dup.status_code, 400)
        self.assertIn("error", res_dup.json)

        # 3. Login test user
        login_payload = {
            "email": self.test_email,
            "password": self.test_password
        }
        res_login = self.app.post('/api/auth/login', 
                                   data=json.dumps(login_payload), 
                                   content_type='application/json')
        self.assertEqual(res_login.status_code, 200)
        self.assertIn("token", res_login.json)
        token = res_login.json["token"]

        # 4. Get /api/auth/me without token (should fail)
        res_me_fail = self.app.get('/api/auth/me')
        self.assertEqual(res_me_fail.status_code, 401)

        # 5. Get /api/auth/me with token (should succeed)
        res_me_success = self.app.get('/api/auth/me', headers={
            'Authorization': f'Bearer {token}'
        })
        self.assertEqual(res_me_success.status_code, 200)
        self.assertEqual(res_me_success.json["email"], self.test_email)

        # 6. Test existing protected endpoint without token (should fail)
        res_clients_fail = self.app.get('/api/clients')
        self.assertEqual(res_clients_fail.status_code, 401)

        # 7. Test existing protected endpoint with token (should succeed)
        res_clients_success = self.app.get('/api/clients', headers={
            'Authorization': f'Bearer {token}'
        })
        self.assertEqual(res_clients_success.status_code, 200)

if __name__ == "__main__":
    unittest.main()
