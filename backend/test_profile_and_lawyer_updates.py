import unittest
import psycopg2
import psycopg2.extras
import requests

BASE_URL = 'http://localhost:5000'
DB_PARAMS = "dbname=law_firm_db user=postgres password=root123 host=127.0.0.1 port=5433"

class TestProfileAndLawyerUpdates(unittest.TestCase):
    def setUp(self):
        self.senior_email = 'senior_profile_test@lawfirm.com'
        self.advocate_email = 'advocate_profile_test@lawfirm.com'
        self.password = 'TestPass123!'

        # Clean up existing test users
        conn = psycopg2.connect(DB_PARAMS)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE email IN (%s, %s, %s, %s);",
                       (self.senior_email, self.advocate_email, 'updated_senior@lawfirm.com', 'updated_advocate@lawfirm.com'))
        conn.commit()
        cursor.close()
        conn.close()

        # Register Senior Partner
        requests.post(f"{BASE_URL}/api/auth/register", json={
            "full_name": "Senior Profile Test",
            "email": self.senior_email,
            "password": self.password,
            "role": "Senior Partner / Managing Partner",
            "phone": "9998887771"
        })

        # Register Advocate
        requests.post(f"{BASE_URL}/api/auth/register", json={
            "full_name": "Advocate Profile Test",
            "email": self.advocate_email,
            "password": self.password,
            "role": "Associate Advocate",
            "phone": "9991112229"
        })

        # Approve users directly in DB
        conn = psycopg2.connect(DB_PARAMS)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET approval_status = 'Approved' WHERE email IN (%s, %s);", (self.senior_email, self.advocate_email))
        conn.commit()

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

        # Login as Advocate
        res_adv = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": self.advocate_email,
            "password": self.password
        })
        self.advocate_token = res_adv.json().get('token')

    def test_own_profile_update(self):
        headers = {'Authorization': f'Bearer {self.advocate_token}'}
        res = requests.put(f"{BASE_URL}/api/auth/profile", json={
            "full_name": "Updated Advocate Name",
            "email": "updated_advocate@lawfirm.com",
            "phone": "+91 9876543210"
        }, headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json().get('user', {}).get('full_name'), "Updated Advocate Name")

    def test_senior_partner_edits_existing_lawyer(self):
        headers = {'Authorization': f'Bearer {self.senior_token}'}
        res = requests.put(f"{BASE_URL}/api/admin/users/{self.advocate_id}/update", json={
            "full_name": "Senior Partner Modified Advocate",
            "email": "updated_advocate_by_senior@lawfirm.com",
            "phone": "+91 9000000001",
            "role": "Senior Advocate",
            "approval_status": "Approved"
        }, headers=headers)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json().get('user', {}).get('role'), "Senior Advocate")
        self.assertEqual(res.json().get('user', {}).get('full_name'), "Senior Partner Modified Advocate")

    def tearDown(self):
        conn = psycopg2.connect(DB_PARAMS)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE email IN (%s, %s, %s, %s);",
                       (self.senior_email, self.advocate_email, 'updated_advocate@lawfirm.com', 'updated_advocate_by_senior@lawfirm.com'))
        conn.commit()
        cursor.close()
        conn.close()

if __name__ == '__main__':
    unittest.main()
