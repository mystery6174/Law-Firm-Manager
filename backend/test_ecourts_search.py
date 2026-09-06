import unittest
import json
import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from app import app

class TestECourtsSearch(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

        email = f"ecourts_test_{int(time.time() * 1000)}@lawfirm.com"

        # Register & Login
        self.app.post('/api/auth/register', json={
            'full_name': 'Precedent Lawyer',
            'email': email,
            'password': 'password123',
            'role': 'Advocate'
        })
        
        login_res = self.app.post('/api/auth/login', json={
            'email': email,
            'password': 'password123'
        })
        data = json.loads(login_res.data)
        self.token = data.get('token')
        self.headers = {'Authorization': f'Bearer {self.token}'}

        # Create Client & Case
        c_res = self.app.post('/api/clients', headers=self.headers, json={'full_name': 'eCourts Client'})
        client_id = json.loads(c_res.data)['client_id']
        cnr = f"MH{int(time.time() * 1000)}"
        case_res = self.app.post('/api/cases', headers=self.headers, json={
            'client_id': client_id,
            'case_title': 'Arnesh Kumar Reliance Matter',
            'cnr_number': cnr
        })
        self.case_id = json.loads(case_res.data)['case_id']

    def test_search_and_import(self):
        # 1. Search Judgments by Query "Arnesh" (returns DB + Live results)
        res = self.app.get('/api/ecourts/landmark-judgments?q=Arnesh', headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertGreaterEqual(data['total'], 1)
        
        first_item = data['results'][0]

        # 2. Search by Category "Cheque"
        res_cat = self.app.get('/api/ecourts/landmark-judgments?category=Cheque', headers=self.headers)
        self.assertEqual(res_cat.status_code, 200)

        # 3. Import Judgment into Case Precedents
        imp_res = self.app.post(f'/api/cases/{self.case_id}/import-landmark-precedent', headers=self.headers, json=first_item)
        self.assertEqual(imp_res.status_code, 201)

        # 4. Verify case precedents list
        precs_res = self.app.get(f'/api/cases/{self.case_id}/precedents', headers=self.headers)
        self.assertEqual(precs_res.status_code, 200)
        precs = json.loads(precs_res.data)
        self.assertGreaterEqual(len(precs), 1)

if __name__ == '__main__':
    unittest.main()
