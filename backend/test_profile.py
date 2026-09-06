import unittest
import json
import psycopg2
from app import app, get_db_connection

class TestProfile(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "testprofile@example.com"
        self.test_password = "password123"
        self.test_fullname = "Profile Advocate"
        
        self.conflict_email = "conflictuser@example.com"
        
        self.cleanup()
        
        self.token = self.create_test_auth()
        self.create_conflict_user()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM users WHERE email IN (%s, %s);", (self.test_email, self.conflict_email))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print("Database cleanup failed:", e)

    def create_test_auth(self):
        # Register user
        register_payload = {
            "full_name": self.test_fullname,
            "email": self.test_email,
            "password": self.test_password,
            "role": "Advocate",
            "phone": "9998887776"
        }
        self.app.post('/api/auth/register', 
                      data=json.dumps(register_payload), 
                      content_type='application/json')
                      
        # Login user
        login_payload = {
            "email": self.test_email,
            "password": self.test_password
        }
        res_login = self.app.post('/api/auth/login', 
                                   data=json.dumps(login_payload), 
                                   content_type='application/json')
        return res_login.json["token"]

    def create_conflict_user(self):
        register_payload = {
            "full_name": "Conflict User",
            "email": self.conflict_email,
            "password": "password123",
            "role": "Associate",
            "phone": "1234567890"
        }
        self.app.post('/api/auth/register', 
                      data=json.dumps(register_payload), 
                      content_type='application/json')

    def test_profile_updates(self):
        # 1. Update basic profile info (Full Name, Phone, Role)
        update_payload = {
            "full_name": "Updated Profile Name",
            "email": self.test_email,
            "role": "Partner",
            "phone": "1112223333"
        }
        res = self.app.put('/api/auth/profile',
                            data=json.dumps(update_payload),
                            content_type='application/json',
                            headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json["user"]["full_name"], "Updated Profile Name")
        self.assertEqual(res.json["user"]["role"], "Partner")
        self.assertEqual(res.json["user"]["phone"], "1112223333")

        # 2. Attempt update to conflicting email
        conflict_payload = {
            "full_name": "Updated Profile Name",
            "email": self.conflict_email,
            "role": "Partner"
        }
        res_conflict = self.app.put('/api/auth/profile',
                                     data=json.dumps(conflict_payload),
                                     content_type='application/json',
                                     headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res_conflict.status_code, 400)
        self.assertIn("already in use", res_conflict.json["error"])

        # 3. Update Password
        pw_payload = {
            "full_name": "Updated Profile Name",
            "email": self.test_email,
            "role": "Partner",
            "password": "newpassword123"
        }
        res_pw = self.app.put('/api/auth/profile',
                               data=json.dumps(pw_payload),
                               content_type='application/json',
                               headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res_pw.status_code, 200)

        # Verify old password login fails
        login_fail_res = self.app.post('/api/auth/login', 
                                       data=json.dumps({
                                           "email": self.test_email,
                                           "password": self.test_password
                                       }), 
                                       content_type='application/json')
        self.assertEqual(login_fail_res.status_code, 401)

        # Verify new password login succeeds
        login_success_res = self.app.post('/api/auth/login', 
                                          data=json.dumps({
                                              "email": self.test_email,
                                              "password": "newpassword123"
                                          }), 
                                          content_type='application/json')
        self.assertEqual(login_success_res.status_code, 200)
        self.assertIn("token", login_success_res.json)

if __name__ == "__main__":
    unittest.main()
