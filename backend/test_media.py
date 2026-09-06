import unittest
import json
import os
import io
import shutil
import psycopg2
from app import app, get_db_connection

class TestMedia(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "testmediauser@example.com"
        self.test_password = "password123"
        self.test_fullname = "Media Test User"
        self.cleanup()
        
        # Prepare a test user, client, and case
        self.token = self.create_test_auth()
        self.client_id = self.create_test_client()
        self.case_id = self.create_test_case()

    def tearDown(self):
        self.cleanup()

    def cleanup(self):
        # 1. Clean up database
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            # Delete user (cascades or cleans up client/cases manually)
            cursor.execute("DELETE FROM users WHERE email = %s;", (self.test_email,))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print("Database cleanup failed:", e)
            
        # 2. Clean up uploads directory if test files were written
        try:
            uploads_dir = app.config['UPLOAD_FOLDER']
            if os.path.exists(uploads_dir):
                shutil.rmtree(uploads_dir)
                os.makedirs(uploads_dir, exist_ok=True)
        except Exception as e:
            print("Disk cleanup failed:", e)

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
                                 "case_title": "Test Case Title",
                                 "court_name": "Test Court"
                             }), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]

    def test_case_details_notes_and_files(self):
        # 1. Update Case Description
        desc_res = self.app.put(f'/api/cases/{self.case_id}/description',
                                 data=json.dumps({"description": "This is a detailed case description."}),
                                 content_type='application/json',
                                 headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(desc_res.status_code, 200)
        
        # Verify description in details
        detail_res = self.app.get(f'/api/cases/{self.case_id}/details',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(detail_res.status_code, 200)
        self.assertEqual(detail_res.json["description"], "This is a detailed case description.")

        # 2. Add Case Note
        note_res = self.app.post(f'/api/cases/{self.case_id}/notes',
                                  data=json.dumps({"note_text": "Investigated evidence photo."}),
                                  content_type='application/json',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(note_res.status_code, 201)
        self.assertIn("note", note_res.json)
        
        # Get Case Notes
        notes_res = self.app.get(f'/api/cases/{self.case_id}/notes',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(notes_res.status_code, 200)
        self.assertEqual(len(notes_res.json), 1)
        self.assertEqual(notes_res.json[0]["note_text"], "Investigated evidence photo.")

        # 3. Upload File
        file_data = {
            'file': (io.BytesIO(b"dummy image data content"), 'evidence.jpg')
        }
        upload_res = self.app.post(f'/api/cases/{self.case_id}/files',
                                    data=file_data,
                                    content_type='multipart/form-data',
                                    headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(upload_res.status_code, 201)
        self.assertIn("file", upload_res.json)
        file_id = upload_res.json["file"]["file_id"]

        # Get Case Files
        files_res = self.app.get(f'/api/cases/{self.case_id}/files',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(files_res.status_code, 200)
        self.assertEqual(len(files_res.json), 1)
        self.assertEqual(files_res.json[0]["file_name"], "evidence.jpg")
        self.assertEqual(files_res.json[0]["file_type"], "image")

        # 4. Serve Case File
        serve_res = self.app.get(f'/api/files/{file_id}',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(serve_res.status_code, 200)
        self.assertEqual(serve_res.data, b"dummy image data content")

        # Unauthenticated serve should fail
        serve_fail_res = self.app.get(f'/api/files/{file_id}')
        self.assertEqual(serve_fail_res.status_code, 401)

if __name__ == "__main__":
    unittest.main()
