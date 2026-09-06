import unittest
import psycopg2
import psycopg2.extras
import requests

BASE_URL = 'http://localhost:5000'
DB_PARAMS = "dbname=law_firm_db user=postgres password=root123 host=127.0.0.1 port=5433"

class TestLawyerManagement(unittest.TestCase):
    def setUp(self):
        self.senior_email = 'senior_partner_test@lawfirm.com'
        self.advocate_email = 'junior_test_advocate@lawfirm.com'
        self.password = 'TestPass123!'

        # Clean up existing test users
        conn = psycopg2.connect(DB_PARAMS)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE email IN (%s, %s);", (self.senior_email, self.advocate_email))
        conn.commit()
        cursor.close()
        conn.close()

        # Register Senior Partner
        requests.post(f"{BASE_URL}/api/auth/register", json={
            "full_name": "Senior Managing Partner Test",
            "email": self.senior_email,
            "password": self.password,
            "role": "Senior Partner / Managing Partner",
            "phone": "9998887776"
        })

        # Register Junior Advocate
        requests.post(f"{BASE_URL}/api/auth/register", json={
            "full_name": "Junior Test Advocate",
            "email": self.advocate_email,
            "password": self.password,
            "role": "Associate Advocate",
            "phone": "9991112223"
        })

        # Approve Senior Partner directly in DB
        conn = psycopg2.connect(DB_PARAMS)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET approval_status = 'Approved' WHERE email IN (%s, %s);", (self.senior_email, self.advocate_email))
        conn.commit()

        # Get user IDs
        cursor.execute("SELECT user_id FROM users WHERE email = %s;", (self.advocate_email,))
        self.advocate_id = cursor.fetchone()[0]
        cursor.close()
        conn.close()

        # Login as Senior Partner
        res = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": self.senior_email,
            "password": self.password
        })
        self.senior_token = res.json().get('token')

        # Login as Advocate to get token
        res_adv = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": self.advocate_email,
            "password": self.password
        })
        self.advocate_token = res_adv.json().get('token')

    def test_role_promotion_and_revocation(self):
        headers = {'Authorization': f'Bearer {self.senior_token}'}

        # 1. Promote role to Senior Advocate
        res_role = requests.post(f"{BASE_URL}/api/admin/users/{self.advocate_id}/role", json={
            "role": "Senior Advocate"
        }, headers=headers)
        self.assertEqual(res_role.status_code, 200)
        self.assertIn("Senior Advocate", res_role.json().get('message', ''))

        # 2. Revoke Advocate Access
        res_revoke = requests.post(f"{BASE_URL}/api/admin/users/{self.advocate_id}/approval", json={
            "action": "revoke"
        }, headers=headers)
        self.assertEqual(res_revoke.status_code, 200)
        self.assertIn("Revoked", res_revoke.json().get('message', ''))

        # 3. Test active token of revoked advocate is immediately blocked!
        adv_headers = {'Authorization': f'Bearer {self.advocate_token}'}
        res_blocked_api = requests.get(f"{BASE_URL}/api/cases", headers=adv_headers)
        self.assertEqual(res_blocked_api.status_code, 403)
        self.assertIn("Access revoked", res_blocked_api.json().get('error', ''))

        # 4. Test login attempt of revoked advocate is blocked
        res_blocked_login = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": self.advocate_email,
            "password": self.password
        })
        self.assertEqual(res_blocked_login.status_code, 403)

        # 5. Re-instate / Approve Access
        res_grant = requests.post(f"{BASE_URL}/api/admin/users/{self.advocate_id}/approval", json={
            "action": "approve"
        }, headers=headers)
        self.assertEqual(res_grant.status_code, 200)

        # 6. Verify token works again
        res_restored = requests.get(f"{BASE_URL}/api/cases", headers=adv_headers)
        self.assertEqual(res_restored.status_code, 200)

    def tearDown(self):
        conn = psycopg2.connect(DB_PARAMS)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE email IN (%s, %s);", (self.senior_email, self.advocate_email))
        conn.commit()
        cursor.close()
        conn.close()

if __name__ == '__main__':
    unittest.main()
