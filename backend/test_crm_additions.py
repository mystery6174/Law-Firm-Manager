import unittest
import json
import os
import shutil
import psycopg2
from app import app, get_db_connection

class TestCRMAdditions(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True
        self.test_email = "crmadditions@example.com"
        self.test_password = "password123"
        self.test_fullname = "CRM Partner"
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
                             data=json.dumps({"full_name": "CRM Client"}), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["client_id"]

    def create_test_case(self):
        res = self.app.post('/api/cases', 
                             data=json.dumps({
                                 "client_id": self.client_id,
                                 "case_title": "CRM Case Title",
                                 "court_name": "CRM Court"
                             }), 
                             content_type='application/json',
                             headers={'Authorization': f'Bearer {self.token}'})
        return res.json["case_id"]

    def test_crm_core_features(self):
        # 1. Update Case Procedural Stage
        stage_res = self.app.put(f'/api/cases/{self.case_id}/stage',
                                  data=json.dumps({"current_stage": "Evidence Stage"}),
                                  content_type='application/json',
                                  headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(stage_res.status_code, 200)

        # Check in details GET
        details_res = self.app.get(f'/api/cases/{self.case_id}/details',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(details_res.json["current_stage"], "Evidence Stage")

        # 2. Add Billing hours log
        bill_payload = {
            "description": "Drafting Response Brief",
            "rate": 150.00,
            "hours": 3.5
        }
        bill_res = self.app.post(f'/api/cases/{self.case_id}/billing',
                                 data=json.dumps(bill_payload),
                                 content_type='application/json',
                                 headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(bill_res.status_code, 201)
        billing_id = bill_res.json["billing_item"]["billing_id"]

        # 3. Add Expense log
        exp_payload = {
            "description": "Court Filing Fee",
            "amount": 250.00,
            "incurred_date": "2026-07-25"
        }
        exp_res = self.app.post(f'/api/cases/{self.case_id}/expenses',
                                data=json.dumps(exp_payload),
                                content_type='application/json',
                                headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(exp_res.status_code, 201)
        expense_id = exp_res.json["expense_item"]["expense_id"]

        # 4. Fetch Billing and check aggregates
        bill_get = self.app.get(f'/api/cases/{self.case_id}/billing',
                                headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(bill_get.status_code, 200)
        self.assertEqual(len(bill_get.json["items"]), 1)
        self.assertEqual(bill_get.json["total"], 525.00) # 150 * 3.5 = 525

        # 5. Fetch Expenses and check aggregates
        exp_get = self.app.get(f'/api/cases/{self.case_id}/expenses',
                               headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(exp_get.status_code, 200)
        self.assertEqual(len(exp_get.json["items"]), 1)
        self.assertEqual(exp_get.json["total"], 250.00)

        # 6. Upload file with a Category tag
        # Create a mock text file
        mock_file_path = "mock_evidence.txt"
        with open(mock_file_path, "w") as f:
            f.write("Evidence content.")

        try:
            with open(mock_file_path, "rb") as mock_file:
                upload_res = self.app.post(f'/api/cases/{self.case_id}/files',
                                            data={
                                                "file": (mock_file, "mock_evidence.txt"),
                                                "category": "Exhibits"
                                            },
                                            headers={'Authorization': f'Bearer {self.token}'})
            self.assertEqual(upload_res.status_code, 201)
            self.assertEqual(upload_res.json["file"]["category"], "Exhibits")
        finally:
            if os.path.exists(mock_file_path):
                os.remove(mock_file_path)

        # 7. Update Client Payment Status & check aggregates
        pay_res = self.app.put(f'/api/clients/{self.client_id}/payment-status',
                               data=json.dumps({"payment_status": "Paid"}),
                               content_type='application/json',
                               headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(pay_res.status_code, 200)

        # Get Clients to check aggregates
        clients_res = self.app.get('/api/clients',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(clients_res.status_code, 200)
        
        client_data = next((c for c in clients_res.json if c["client_id"] == self.client_id), None)
        self.assertIsNotNone(client_data)
        self.assertEqual(float(client_data["total_payment_amount"]), 775.00)
        self.assertEqual(client_data["payment_status"], "Paid")

        # 8. Delete Billing and Expense logs
        del_bill = self.app.delete(f'/api/billing/{billing_id}',
                                    headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(del_bill.status_code, 200)

        del_exp = self.app.delete(f'/api/expenses/{expense_id}',
                                   headers={'Authorization': f'Bearer {self.token}'})
        self.assertEqual(del_exp.status_code, 200)

if __name__ == "__main__":
    unittest.main()
