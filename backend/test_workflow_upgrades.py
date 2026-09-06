import unittest
import json
import datetime
from app import app, get_db_connection

class TestWorkflowUpgrades(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "workflow@example.com"
        self.test_password = "password123"
        self.cleanup()
        
        self.token = self.create_test_auth()
        self.client_id = self.create_test_client()
        
        # Retrieve user_id of registered test advocate
        self.user_id = self.get_test_user_id()
        self.case_id = self.create_test_case()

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
            cursor.execute("DELETE FROM case_notes WHERE case_id IN (SELECT case_id FROM cases WHERE case_title = 'Workflow Test Case');")
            cursor.execute("DELETE FROM hearings WHERE case_id IN (SELECT case_id FROM cases WHERE case_title = 'Workflow Test Case');")
            cursor.execute("DELETE FROM tasks WHERE case_id IN (SELECT case_id FROM cases WHERE case_title = 'Workflow Test Case');")
            cursor.execute("UPDATE cases SET lead_attorney_id = NULL WHERE lead_attorney_id = (SELECT user_id FROM users WHERE email = %s);", (self.test_email,))
            cursor.execute("DELETE FROM cases WHERE case_title = 'Workflow Test Case';")
            cursor.execute("DELETE FROM clients WHERE full_name = 'Workflow Client';")
            cursor.execute("DELETE FROM users WHERE email = %s;", (self.test_email,))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print("Database cleanup failed:", e)

    def create_test_auth(self):
        register_payload = {
            "full_name": "Workflow Advocate",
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
                             data=json.dumps({"full_name": "Workflow Client"}), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["client_id"]

    def create_test_case(self):
        payload = {
            "client_id": self.client_id,
            "case_title": "Workflow Test Case",
            "lead_attorney_id": self.user_id
        }
        res = self.app.post('/api/cases', 
                             data=json.dumps(payload), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]

    def test_hearing_prep_task_seeder(self):
        # Schedule a hearing 10 days from now
        hearing_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        
        hearing_payload = {
            "hearing_date": hearing_date,
            "purpose": "Evidence Cross Examination"
        }
        
        # POST to add_case_hearing
        res = self.app.post(f'/api/cases/{self.case_id}/hearings',
                             data=json.dumps(hearing_payload),
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res.status_code, 201)
        
        # Verify that 3 default tasks were created in database
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT title, due_date FROM tasks WHERE case_id = %s ORDER BY due_date ASC;", (self.case_id,))
        tasks = cursor.fetchall()
        cursor.close()
        conn.close()
        
        self.assertEqual(len(tasks), 3)
        
        expected_date_3 = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
        expected_date_2 = (datetime.date.today() + datetime.timedelta(days=8)).isoformat()
        expected_date_1 = (datetime.date.today() + datetime.timedelta(days=9)).isoformat()
        
        # Check task titles and relative deadline offsets
        self.assertEqual(tasks[0][0], "Review case pleadings and facts summary")
        self.assertEqual(tasks[0][1].isoformat(), expected_date_3)
        
        self.assertEqual(tasks[1][0], "Coordinate exhibit files and evidence documents")
        self.assertEqual(tasks[1][1].isoformat(), expected_date_2)
        
        self.assertEqual(tasks[2][0], "Conduct pre-hearing consultation with client")
        self.assertEqual(tasks[2][1].isoformat(), expected_date_1)

    def test_internal_notes_visibility(self):
        # 1. Create a public note
        public_payload = {
            "note_text": "This update is visible to everyone, including clients.",
            "is_internal": False
        }
        self.app.post(f'/api/cases/{self.case_id}/notes',
                      data=json.dumps(public_payload),
                      content_type='application/json',
                      headers={'Authorization': f'Bearer {self.token}'})
                      
        # 2. Create an internal note
        internal_payload = {
            "note_text": "This strategy note contains private litigation defenses.",
            "is_internal": True
        }
        self.app.post(f'/api/cases/{self.case_id}/notes',
                      data=json.dumps(internal_payload),
                      content_type='application/json',
                      headers={'Authorization': f'Bearer {self.token}'})

        # 3. GET all notes (unfiltered)
        res_all = self.app.get(f'/api/cases/{self.case_id}/notes',
                               headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res_all.status_code, 200)
        self.assertEqual(len(res_all.json), 2)
        
        # 4. GET only client-facing notes
        res_client = self.app.get(f'/api/cases/{self.case_id}/notes?client_facing=true',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(res_client.status_code, 200)
        self.assertEqual(len(res_client.json), 1)
        self.assertEqual(res_client.json[0]["note_text"], "This update is visible to everyone, including clients.")
        self.assertEqual(res_client.json[0]["is_internal"], False)

if __name__ == "__main__":
    unittest.main()
