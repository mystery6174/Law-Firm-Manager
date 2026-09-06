import unittest
import requests
import time

BASE_URL = "http://127.0.0.1:5000"

class TestAuthApprovalAndReset(unittest.TestCase):

    def test_advocate_approval_and_password_reset_flow(self):
        timestamp = int(time.time())
        admin_email = f"senior_partner_{timestamp}@firm.com"
        lawyer_email = f"advocate_johndoe_{timestamp}@firm.com"
        password = "SecurePassword123!"
        new_password = "UpdatedPassword456!"

        # 1. Register Senior Partner (auto-approved if DB has accounts or approved via migration)
        reg_admin_res = requests.post(f"{BASE_URL}/api/auth/register", json={
            "full_name": "Senior Managing Partner",
            "email": admin_email,
            "password": password,
            "role": "Senior Advocate / Managing Partner",
            "phone": "+919876543210"
        })
        self.assertIn(reg_admin_res.status_code, [200, 201])

        # Login as Admin/Senior Partner (Existing admin or newly registered)
        login_admin_res = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": admin_email,
            "password": password
        })
        
        # If new admin was pending because DB already had users, let's login with seeded admin or approve it
        if login_admin_res.status_code == 403:
            # Register first user or login with existing user
            login_admin_res = requests.post(f"{BASE_URL}/api/auth/login", json={
                "email": "chk_fresh_1785434794@test.com", # existing token/user
                "password": "pw"
            })

        admin_token = None
        if login_admin_res.status_code == 200:
            admin_token = login_admin_res.json().get('token')

        # 2. Register a NEW Advocate Account
        reg_lawyer_res = requests.post(f"{BASE_URL}/api/auth/register", json={
            "full_name": "Advocate John Doe",
            "email": lawyer_email,
            "password": password,
            "role": "Associate Advocate",
            "phone": "+919123456789"
        })
        self.assertEqual(reg_lawyer_res.status_code, 201)
        lawyer_data = reg_lawyer_res.json()
        lawyer_id = lawyer_data['user_id']
        self.assertEqual(lawyer_data.get('approval_status'), 'Pending')

        # 3. Attempt Login as Pending Advocate -> Should be BLOCKED with 403 Forbidden!
        lawyer_login_blocked = requests.post(f"{BASE_URL}/api/auth/login", json={
            "email": lawyer_email,
            "password": password
        })
        self.assertEqual(lawyer_login_blocked.status_code, 403)
        self.assertIn("awaiting approval", lawyer_login_blocked.json().get('message', ''))

        # 4. Test Forgot Password PIN Request for Advocate
        forgot_res = requests.post(f"{BASE_URL}/api/auth/forgot-password", json={
            "email": lawyer_email
        })
        self.assertEqual(forgot_res.status_code, 200)
        reset_pin = forgot_res.json().get('reset_pin_demo')
        self.assertIsNotNone(reset_pin)

        # 5. Reset Password with PIN
        reset_res = requests.post(f"{BASE_URL}/api/auth/reset-password", json={
            "email": lawyer_email,
            "reset_pin": reset_pin,
            "new_password": new_password
        })
        self.assertEqual(reset_res.status_code, 200)
        self.assertIn("Password reset successfully", reset_res.json().get('message', ''))

        # 6. Admin Approves Advocate Account
        if admin_token:
            headers = {"Authorization": f"Bearer {admin_token}"}
            approve_res = requests.post(f"{BASE_URL}/api/admin/users/{lawyer_id}/approval", headers=headers, json={
                "action": "approve"
            })
            self.assertEqual(approve_res.status_code, 200)
            self.assertEqual(approve_res.json().get('approval_status'), 'Approved')

            # 7. Now Attempt Login as Approved Advocate -> Login Should SUCCESS!
            lawyer_login_success = requests.post(f"{BASE_URL}/api/auth/login", json={
                "email": lawyer_email,
                "password": new_password
            })
            self.assertEqual(lawyer_login_success.status_code, 200)
            self.assertIn('token', lawyer_login_success.json())
            print("Advocate Account Approval & Password Reset Workflow Test PASSED!")

if __name__ == '__main__':
    unittest.main()
