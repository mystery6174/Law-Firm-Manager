import unittest
import json
import datetime
import os
from app import app, get_db_connection

class TestReminders(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "reminders@example.com"
        self.test_password = "password123"
        
        # Clean up database first
        self.cleanup()
        
        # Authenticate and set up test records
        self.token = self.create_test_auth()
        self.client_id = self.create_test_client()
        
        # Retrieve user_id of registered test advocate
        self.user_id = self.get_test_user_id()
        self.case_id = self.create_test_case()
        
        # Determine the date of tomorrow
        self.tomorrow_str = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        self.yesterday_str = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()

    def tearDown(self):
        self.cleanup()

    def get_test_user_id(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM users WHERE email = %s;", (self.test_email,))
        uid = cursor.fetchone()[0]
        cursor.close()
        conn.close()
        return uid

    def cleanup(self):
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # Remove hearing entries, task entries, cases, clients, and users created during test
            cursor.execute("DELETE FROM hearings WHERE case_id IN (SELECT case_id FROM cases WHERE case_title = 'Reminders Test Case');")
            cursor.execute("DELETE FROM tasks WHERE case_id IN (SELECT case_id FROM cases WHERE case_title = 'Reminders Test Case');")
            cursor.execute("UPDATE cases SET lead_attorney_id = NULL WHERE lead_attorney_id = (SELECT user_id FROM users WHERE email = %s);", (self.test_email,))
            cursor.execute("DELETE FROM cases WHERE case_title = 'Reminders Test Case';")
            cursor.execute("DELETE FROM clients WHERE full_name = 'Reminders Client';")
            cursor.execute("DELETE FROM users WHERE email = %s;", (self.test_email,))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print("Database cleanup failed:", e)

    def create_test_auth(self):
        register_payload = {
            "full_name": "Reminder Advocate",
            "email": self.test_email,
            "password": self.test_password,
            "role": "Advocate"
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
                             data=json.dumps({"full_name": "Reminders Client"}), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["client_id"]

    def create_test_case(self):
        payload = {
            "client_id": self.client_id,
            "case_title": "Reminders Test Case",
            "lead_attorney_id": self.user_id
        }
        res = self.app.post('/api/cases', 
                             data=json.dumps(payload), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]

    def test_reminders_triggering(self):
        # 1. Create a hearing scheduled for TOMORROW
        hearing_payload = {
            "hearing_date": self.tomorrow_str,
            "purpose": "Arguments of Counsel"
        }
        self.app.post(f'/api/cases/{self.case_id}/hearings',
                      data=json.dumps(hearing_payload),
                      content_type='application/json',
                      headers={'Authorization': f'Bearer {self.token}'})

        # 2. Create a hearing scheduled for YESTERDAY (should NOT trigger a reminder)
        old_hearing_payload = {
            "hearing_date": self.yesterday_str,
            "purpose": "Filing Stages"
        }
        self.app.post(f'/api/cases/{self.case_id}/hearings',
                      data=json.dumps(old_hearing_payload),
                      content_type='application/json',
                      headers={'Authorization': f'Bearer {self.token}'})

        # 3. Create a task due TOMORROW
        task_payload = {
            "title": "Prepare final arguments report",
            "due_date": self.tomorrow_str,
            "assigned_to": self.user_id
        }
        self.app.post(f'/api/cases/{self.case_id}/tasks',
                      data=json.dumps(task_payload),
                      content_type='application/json',
                      headers={'Authorization': f'Bearer {self.token}'})

        # 4. Trigger the reminders dispatch service endpoint
        res = self.app.post('/api/dashboard/trigger-reminders',
                             headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res.status_code, 200)
        
        data = res.json
        self.assertGreaterEqual(data["hearings_count"], 1)
        self.assertGreaterEqual(data["tasks_count"], 1)
        
        test_hearings = [h for h in data["hearings"] if h["attorney_email"] == self.test_email]
        test_tasks = [t for t in data["tasks"] if t["attorney_email"] == self.test_email]
        
        self.assertEqual(len(test_hearings), 1)
        self.assertEqual(len(test_tasks), 1)

        # 5. Verify the log file was updated
        log_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reminders_sent.log')
        self.assertTrue(os.path.exists(log_file_path))
        with open(log_file_path, 'r', encoding='utf-8') as log_file:
            log_content = log_file.read()
            self.assertIn("Arguments of Counsel", log_content)
            self.assertIn("Prepare final arguments report", log_content)

if __name__ == "__main__":
    unittest.main()
