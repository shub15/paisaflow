"""
Quick API Test Script for Reserve and Budget Tier Endpoints
Run this after starting the server to verify endpoints are working.
"""
import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

# Test credentials (update with actual test user)
TEST_EMAIL = "test@example.com"
TEST_PASSWORD = "Testpassword123"


def login():
    """Login and get access token"""
    response = requests.post(
        f"{BASE_URL}/auth/login",
        data={
            "username": TEST_EMAIL,
            "password": TEST_PASSWORD
        }
    )
    if response.status_code == 200:
        return response.json()["access_token"]
    else:
        print(f"Login failed: {response.text}")
        return None


def test_reserve_endpoints(token):
    """Test reserve endpoints"""
    headers = {"Authorization": f"Bearer {token}"}
    
    print("\n=== Testing Reserve Endpoints ===\n")
    
    # 1. Get reserve status
    print("1. GET /reserves/status")
    response = requests.get(f"{BASE_URL}/reserves/status", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 2. Get reserve summary
    print("2. GET /reserves/summary")
    response = requests.get(f"{BASE_URL}/reserves/summary", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 3. Get allocation recommendations
    print("3. GET /reserves/recommendations?available_amount=10000")
    response = requests.get(
        f"{BASE_URL}/reserves/recommendations",
        headers=headers,
        params={"available_amount": 10000}
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 4. Allocate to reserve
    print("4. POST /reserves/allocate")
    response = requests.post(
        f"{BASE_URL}/reserves/allocate",
        headers=headers,
        json={
            "layer": "immediate_access",
            "amount": 5000.0,
            "note": "Test allocation"
        }
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 5. Get transaction history
    print("5. GET /reserves/history")
    response = requests.get(f"{BASE_URL}/reserves/history", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")


def test_budget_tier_endpoints(token):
    """Test budget tier endpoints"""
    headers = {"Authorization": f"Bearer {token}"}
    
    print("\n=== Testing Budget Tier Endpoints ===\n")
    
    # 1. Get current tier
    print("1. GET /budget-tiers/current")
    response = requests.get(f"{BASE_URL}/budget-tiers/current", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 2. Check expense impact
    print("2. POST /budget-tiers/check-expense")
    response = requests.post(
        f"{BASE_URL}/budget-tiers/check-expense",
        headers=headers,
        json={
            "amount": 2000.0,
            "category": "entertainment"
        }
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 3. Get spending limit
    print("3. GET /budget-tiers/spending-limit")
    response = requests.get(f"{BASE_URL}/budget-tiers/spending-limit", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 4. Get tier progress
    print("4. GET /budget-tiers/progress")
    response = requests.get(f"{BASE_URL}/budget-tiers/progress", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 5. Get forecast
    print("5. GET /budget-tiers/forecast?months_ahead=3")
    response = requests.get(
        f"{BASE_URL}/budget-tiers/forecast",
        headers=headers,
        params={"months_ahead": 3}
    )
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")
    
    # 6. Get analytics
    print("6. GET /budget-tiers/analytics")
    response = requests.get(f"{BASE_URL}/budget-tiers/analytics", headers=headers)
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}\n")


if __name__ == "__main__":
    print("PaisaFlow API Test Script")
    print("=" * 50)
    
    # Login
    print("\nLogging in...")
    token = login()
    
    if token:
        print(f"✓ Login successful! Token: {token[:20]}...")
        
        # Test endpoints
        test_reserve_endpoints(token)
        test_budget_tier_endpoints(token)
        
        print("\n" + "=" * 50)
        print("✓ All tests completed!")
    else:
        print("✗ Login failed. Please check credentials and server status.")
