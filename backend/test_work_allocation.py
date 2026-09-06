import unittest
import json
import psycopg2
from app import app, get_db_connection

class TestWorkAllocation(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "leadattorney@example.com"
        self.test_password = "password123"
        self.test_fullname = "Lead Attorney Partner"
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
            cursor.execute("DELETE FROM users WHERE email = %s;", (self.test_email,))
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
            "role": "Partner",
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

    def create_test_client(self):
        res = self.app.post('/api/clients', 
                             data=json.dumps({"full_name": "Allocation Client"}), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["client_id"]

    def create_test_case(self):
        res = self.app.post('/api/cases', 
                             data=json.dumps({
                                 "client_id": self.client_id,
                                 "case_title": "Allocation Case Title",
                                 "court_name": "Allocation Court"
                             }), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]

    def test_crm_core_upgrades_and_allocation(self):
        # 1. Get Dashboard Stats
        stats_res = self.app.get('/api/dashboard/stats',
                                 headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(stats_res.status_code, 200)
        self.assertIn("active_cases", stats_res.json)
        self.assertIn("total_clients", stats_res.json)
        self.assertIn("upcoming_hearings", stats_res.json)
        self.assertIn("pending_tasks", stats_res.json)

        # 2. Get Users Directory (caseload workload directory)
        users_res = self.app.get('/api/users',
                                 headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(users_res.status_code, 200)
        users = users_res.json
        self.assertTrue(len(users) >= 1)
        test_user_record = next(u for u in users if u["email"] == self.test_email)
        self.assertEqual(test_user_record["role"], "Partner")

        # 3. Assign Lead Attorney to Case
        assign_res = self.app.put(f'/api/cases/{self.case_id}/assign',
                                   data=json.dumps({"lead_attorney_id": test_user_record["user_id"]}),
                                   content_type='application/json',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(assign_res.status_code, 200)

        # Verify cases list reflects lead attorney name
        cases_res = self.app.get('/api/cases',
                                 headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(cases_res.status_code, 200)
        test_case_record = next(c for c in cases_res.json if c["case_id"] == self.case_id)
        self.assertEqual(test_case_record["lead_attorney_name"], self.test_fullname)

        # 4. Toggle Case Status
        status_res = self.app.put(f'/api/cases/{self.case_id}/status',
                                   data=json.dumps({"case_status": "Closed"}),
                                   content_type='application/json',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(status_res.status_code, 200)

        # 5. Add and toggle Task status
        task_res = self.app.post(f'/api/cases/{self.case_id}/tasks',
                                  data=json.dumps({
                                      "title": "Review Case Materials",
                                      "due_date": "2026-09-01",
                                      "assigned_to": test_user_record["user_id"]
                                  }),
                                  content_type='application/json',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(task_res.status_code, 201)
        task_id = task_res.json["task_id"]

        # Toggle to Completed
        task_status_res = self.app.put(f'/api/tasks/{task_id}/status',
                                        data=json.dumps({"status": "Completed"}),
                                        content_type='application/json',
                                        headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(task_status_res.status_code, 200)

if __name__ == "__main__":
    unittest.main()
