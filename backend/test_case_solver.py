import unittest
import json
import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from app import app

class TestCaseSolver(unittest.TestCase):
    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

        email = f"solver_test_{int(time.time() * 1000)}@lawfirm.com"

        # Register/login user to get token
        res = self.app.post('/api/auth/register', json={
            'full_name': 'Strategy Attorney',
            'email': email,
            'password': 'password123',
            'role': 'Senior Partner'
        })
        
        login_res = self.app.post('/api/auth/login', json={
            'email': email,
            'password': 'password123'
        })
        data = json.loads(login_res.data)
        self.token = data.get('token')
        self.headers = {'Authorization': f'Bearer {self.token}'}

        # Create a client & case for testing
        client_res = self.app.post('/api/clients', headers=self.headers, json={
            'full_name': 'Strategy Test Client',
            'contact_number': '9998887776',
            'email': f'client_{int(time.time() * 1000)}@test.com'
        })
        client_id = json.loads(client_res.data)['client_id']

        cnr = f"MH{int(time.time() * 1000)}"
        case_res = self.app.post('/api/cases', headers=self.headers, json={
            'client_id': client_id,
            'case_title': 'State of Maharashtra v. Solver Client',
            'cnr_number': cnr,
            'court_name': 'Sessions Court, Mumbai'
        })
        if case_res.status_code != 201:
            print("CASE RES ERROR:", case_res.status_code, case_res.data)
        self.case_id = json.loads(case_res.data)['case_id']

    def test_strategy_crud_and_generate(self):
        # 1. Update Strategy
        res = self.app.put(f'/api/cases/{self.case_id}/strategy', headers=self.headers, json={
            'theory_of_case': 'Self Defense and Alibi',
            'key_arguments': '1. CCTV footage places client elsewhere.',
            'weaknesses_risks': 'Delay in filing FIR',
            'applicable_sections': 'BNS Sec 105, Evidence Act Sec 11'
        })
        self.assertEqual(res.status_code, 200)

        # 2. Get Strategy
        res = self.app.get(f'/api/cases/{self.case_id}/strategy', headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.data)
        self.assertEqual(data['theory_of_case'], 'Self Defense and Alibi')

        # 3. Add Precedent
        res = self.app.post(f'/api/cases/{self.case_id}/precedents', headers=self.headers, json={
            'title': 'Supreme Court Alibi Ruling',
            'citation': 'AIR 2023 SC 999',
            'court': 'Supreme Court of India',
            'ratio_decidendi': 'Plea of alibi must be established by standard of probability.',
            'favorability': 'Favorable'
        })
        self.assertEqual(res.status_code, 201)
        prec_id = json.loads(res.data)['precedent_id']

        # 4. Add Chronology
        res = self.app.post(f'/api/cases/{self.case_id}/chronology', headers=self.headers, json={
            'event_date': '2026-01-15',
            'event_title': 'Alleged Incident',
            'description': 'Disputed timestamp in police log',
            'is_disputed': True
        })
        self.assertEqual(res.status_code, 201)

        # 5. Add Witness
        res = self.app.post(f'/api/cases/{self.case_id}/witnesses', headers=self.headers, json={
            'witness_name': 'Inspector V. Sharma (PW-1)',
            'witness_type': 'Prosecution',
            'key_testimony': 'Seizure memo signed without independent witnesses',
            'cross_examination_questions': '1. Was panchnama prepared at spot?'
        })
        self.assertEqual(res.status_code, 201)

        # 6. Generate AI Strategy Outline
        res = self.app.post(f'/api/cases/{self.case_id}/strategy/generate', headers=self.headers, json={})
        self.assertEqual(res.status_code, 200)
        gen_data = json.loads(res.data)
        self.assertIn('STRATEGIC CASE RESOLUTION PLAN', gen_data['ai_argument_summary'])

        # 7. Delete Precedent
        res = self.app.delete(f'/api/precedents/{prec_id}', headers=self.headers)
        self.assertEqual(res.status_code, 200)

if __name__ == '__main__':
    unittest.main()
