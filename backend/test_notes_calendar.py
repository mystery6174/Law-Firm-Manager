import unittest
import json
import psycopg2
from app import app, get_db_connection

class TestNotesCalendar(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "caluser@example.com"
        self.test_password = "password123"
        self.test_fullname = "Calendar User"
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
            # Delete tasks assigned by this user first
            cursor.execute("DELETE FROM tasks WHERE assigned_by = (SELECT user_id FROM users WHERE email = %s);", (self.test_email,))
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
            "role": "Advocate",
            "phone": "9876543210"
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
                             data=json.dumps({"full_name": "Test Client"}), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["client_id"]

    def create_test_case(self):
        res = self.app.post('/api/cases', 
                             data=json.dumps({
                                 "client_id": self.client_id,
                                 "case_title": "Test Calendar Case",
                                 "court_name": "Jurisdiction Court"
                             }), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]

    def test_notes_modification_and_calendar(self):
        # 1. Add a note
        note_res = self.app.post(f'/api/cases/{self.case_id}/notes',
                                  data=json.dumps({"note_text": "Original Note Text"}),
                                  content_type='application/json',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(note_res.status_code, 201)
        note_id = note_res.json["note"]["note_id"]

        # 2. Edit the note
        edit_res = self.app.put(f'/api/notes/{note_id}',
                                 data=json.dumps({"note_text": "Edited Note Text"}),
                                 content_type='application/json',
                                 headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(edit_res.status_code, 200)

        # Verify update
        notes_res = self.app.get(f'/api/cases/{self.case_id}/notes',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(notes_res.status_code, 200)
        self.assertEqual(notes_res.json[0]["note_text"], "Edited Note Text")

        # 3. Add Hearing & Task for Calendar
        hearing_res = self.app.post(f'/api/cases/{self.case_id}/hearings',
                                     data=json.dumps({
                                         "hearing_date": "2026-08-15",
                                         "purpose": "Final Arguments"
                                     }),
                                     content_type='application/json',
                                     headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(hearing_res.status_code, 201)

        task_res = self.app.post(f'/api/cases/{self.case_id}/tasks',
                                  data=json.dumps({
                                      "title": "Submit Rejoinder",
                                      "due_date": "2026-08-20"
                                  }),
                                  content_type='application/json',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(task_res.status_code, 201)

        # 4. Fetch Calendar Events
        cal_res = self.app.get('/api/calendar/events',
                                headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(cal_res.status_code, 200)
        events = cal_res.json
        self.assertTrue(len(events) >= 2)
        
        # Check if hearing date is in events
        hearing_dates = [e["date"].split("T")[0] for e in events if e["type"] == "hearing"]
        self.assertIn("2026-08-15", hearing_dates)
        
        # Check if task date is in events
        task_dates = [e["date"].split("T")[0] for e in events if e["type"] == "task"]
        self.assertIn("2026-08-20", task_dates)

        # 5. Delete the Note
        del_res = self.app.delete(f'/api/notes/{note_id}',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(del_res.status_code, 200)

        # Verify deletion
        notes_post_del = self.app.get(f'/api/cases/{self.case_id}/notes',
                                       headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(len(notes_post_del.json), 0)

if __name__ == "__main__":
    unittest.main()
