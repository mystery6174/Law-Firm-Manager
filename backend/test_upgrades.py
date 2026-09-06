import unittest
import json
import os
from app import app, get_db_connection

class TestUpgrades(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "upgrades@example.com"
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
            cursor.execute("UPDATE cases SET lead_attorney_id = NULL WHERE lead_attorney_id = (SELECT user_id FROM users WHERE email = %s);", (self.test_email,))
            cursor.execute("DELETE FROM tasks WHERE assigned_by = (SELECT user_id FROM users WHERE email = %s) OR assigned_to = (SELECT user_id FROM users WHERE email = %s);", (self.test_email, self.test_email))
            cursor.execute("DELETE FROM cases WHERE client_id IN (SELECT client_id FROM clients WHERE full_name = 'Upgrades Client');")
            cursor.execute("DELETE FROM clients WHERE full_name = 'Upgrades Client';")
            cursor.execute("DELETE FROM users WHERE email = %s;", (self.test_email,))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print("Database cleanup failed:", e)

    def create_test_auth(self):
        register_payload = {
            "full_name": "Upgrades Admin",
            "email": self.test_email,
            "password": self.test_password,
            "role": "Partner"
        }
        self.app.post('/api/auth/register', 
                      data=json.dumps(register_payload), 
                      content_type='application/json')
                      
        login_payload = {
            "email": self.test_email,
            "password": self.test_password
        }
        res_login = self.app.post('/api/auth/login', 
                                   data=json.dumps(login_payload), 
                                   content_type='application/json')
        return res_login.json["token"]

    def create_test_client(self):
        res = self.app.post('/api/clients', 
                             data=json.dumps({"full_name": "Upgrades Client"}), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["client_id"]

    def create_test_case(self):
        payload = {
            "client_id": self.client_id,
            "case_title": "Upgrades Case",
            "opposing_counsel_name": "John Doe",
            "opposing_counsel_phone": "9998887776",
            "opposing_counsel_email": "johndoe@opposing.com",
            "opposing_counsel_firm": "Doe & Associates",
            "opposing_notes": "Very aggressive strategy."
        }
        res = self.app.post('/api/cases', 
                             data=json.dumps(payload), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]

    def test_upgrades_endpoints(self):
        # 1. Verify case details fetch opposing counsel details
        details_res = self.app.get(f'/api/cases/{self.case_id}/details',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(details_res.status_code, 200)
        self.assertEqual(details_res.json["opposing_counsel_name"], "John Doe")
        self.assertEqual(details_res.json["opposing_counsel_phone"], "9998887776")
        self.assertEqual(details_res.json["opposing_counsel_email"], "johndoe@opposing.com")
        self.assertEqual(details_res.json["opposing_counsel_firm"], "Doe & Associates")
        self.assertEqual(details_res.json["opposing_notes"], "Very aggressive strategy.")

        # 2. Update opposing counsel details
        update_payload = {
            "opposing_counsel_name": "Jane Smith",
            "opposing_counsel_phone": "5554443332",
            "opposing_counsel_email": "janesmith@opposing.com",
            "opposing_counsel_firm": "Smith Law Office",
            "opposing_notes": "Prefers settling out of court."
        }
        update_res = self.app.put(f'/api/cases/{self.case_id}/opposing-counsel',
                                  data=json.dumps(update_payload),
                                  content_type='application/json',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(update_res.status_code, 200)

        # Check update via details GET
        details_res2 = self.app.get(f'/api/cases/{self.case_id}/details',
                                    headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(details_res2.json["opposing_counsel_name"], "Jane Smith")
        self.assertEqual(details_res2.json["opposing_notes"], "Prefers settling out of court.")

        # 3. Fetch Dashboard Analytics and verify layout
        analytics_res = self.app.get('/api/dashboard/analytics',
                                     headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(analytics_res.status_code, 200)
        self.assertIn("stages_breakdown", analytics_res.json)
        self.assertIn("billing_summary", analytics_res.json)
        self.assertGreaterEqual(analytics_res.json["stages_breakdown"]["Filing"], 1) # our newly created case is in Filing stage
        self.assertGreaterEqual(analytics_res.json["billing_summary"]["total_outstanding"], 0.0) # no charges added yet

if __name__ == "__main__":
    unittest.main()
