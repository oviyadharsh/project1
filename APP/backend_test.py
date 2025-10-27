#!/usr/bin/env python3
"""
Backend API Testing for Skin Disease Diagnosis Application
Tests all backend endpoints with realistic data
"""

import requests
import json
import base64
from datetime import datetime
import time
import os

# Configuration
BASE_URL = "https://skinscanner-2.preview.emergentagent.com/api"
TIMEOUT = 60  # 60 second timeout as mentioned in requirements

def create_test_image_base64():
    """Create a small test image in base64 format for testing"""
    # Create a minimal PNG image (1x1 pixel red dot)
    # This is a valid PNG file encoded in base64
    test_image_b64 = """iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg=="""
    return test_image_b64

def test_health_endpoint():
    """Test the health check endpoint"""
    print("\n=== Testing Health Endpoint ===")
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=10)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
        
        if response.status_code == 200:
            data = response.json()
            if "status" in data and data["status"] == "healthy":
                print("✅ Health endpoint working correctly")
                return True
            else:
                print("❌ Health endpoint returned unexpected response")
                return False
        else:
            print(f"❌ Health endpoint failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Health endpoint error: {str(e)}")
        return False

def test_diagnose_endpoint():
    """Test the main diagnosis endpoint with image and symptoms"""
    print("\n=== Testing Diagnosis Endpoint ===")
    
    # Test data
    test_image = create_test_image_base64()
    test_symptoms = "I have red, itchy patches on my arm that appeared 3 days ago. The area feels warm and slightly swollen."
    
    payload = {
        "image_base64": test_image,
        "symptoms": test_symptoms
    }
    
    try:
        print("Sending diagnosis request...")
        response = requests.post(
            f"{BASE_URL}/diagnose", 
            json=payload, 
            timeout=TIMEOUT,
            headers={"Content-Type": "application/json"}
        )
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Response: {json.dumps(data, indent=2, default=str)}")
            
            # Validate response structure
            required_fields = ["disease_name", "confidence", "description", "recommendations", "severity", "timestamp"]
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                print(f"❌ Missing required fields: {missing_fields}")
                return False
            
            # Validate field types
            if not isinstance(data["recommendations"], list):
                print("❌ Recommendations should be a list")
                return False
                
            if data["confidence"] not in ["High", "Medium", "Low"]:
                print(f"❌ Invalid confidence level: {data['confidence']}")
                return False
                
            if data["severity"] not in ["Mild", "Moderate", "Severe"]:
                print(f"❌ Invalid severity level: {data['severity']}")
                return False
            
            print("✅ Diagnosis endpoint working correctly")
            print(f"   Disease: {data['disease_name']}")
            print(f"   Confidence: {data['confidence']}")
            print(f"   Severity: {data['severity']}")
            return True
            
        else:
            print(f"❌ Diagnosis endpoint failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {error_data}")
            except:
                print(f"Error response: {response.text}")
            return False
            
    except requests.exceptions.Timeout:
        print("❌ Diagnosis endpoint timed out (>60 seconds)")
        return False
    except Exception as e:
        print(f"❌ Diagnosis endpoint error: {str(e)}")
        return False

def test_diagnose_endpoint_error_handling():
    """Test diagnosis endpoint error handling"""
    print("\n=== Testing Diagnosis Endpoint Error Handling ===")
    
    # Test with missing image
    print("Testing with missing image...")
    try:
        payload = {"symptoms": "test symptoms"}
        response = requests.post(f"{BASE_URL}/diagnose", json=payload, timeout=10)
        if response.status_code == 422:  # Validation error expected
            print("✅ Correctly handles missing image")
        else:
            print(f"❌ Unexpected response for missing image: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error testing missing image: {str(e)}")
        return False
    
    # Test with missing symptoms
    print("Testing with missing symptoms...")
    try:
        payload = {"image_base64": create_test_image_base64()}
        response = requests.post(f"{BASE_URL}/diagnose", json=payload, timeout=10)
        if response.status_code == 422:  # Validation error expected
            print("✅ Correctly handles missing symptoms")
        else:
            print(f"❌ Unexpected response for missing symptoms: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error testing missing symptoms: {str(e)}")
        return False
    
    # Test with invalid base64
    print("Testing with invalid base64...")
    try:
        payload = {
            "image_base64": "invalid_base64_data",
            "symptoms": "test symptoms"
        }
        response = requests.post(f"{BASE_URL}/diagnose", json=payload, timeout=30)
        # Should either handle gracefully or return appropriate error
        if response.status_code in [400, 422, 500]:
            print("✅ Handles invalid base64 appropriately")
        else:
            print(f"❌ Unexpected response for invalid base64: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error testing invalid base64: {str(e)}")
        return False
    
    return True

def test_history_endpoint():
    """Test the diagnosis history endpoint"""
    print("\n=== Testing History Endpoint ===")
    
    try:
        response = requests.get(f"{BASE_URL}/history", timeout=10)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"Number of history records: {len(data)}")
            
            if len(data) > 0:
                # Validate structure of first record
                first_record = data[0]
                required_fields = ["id", "disease_name", "confidence", "description", "recommendations", "severity", "symptoms", "timestamp"]
                missing_fields = [field for field in required_fields if field not in first_record]
                
                if missing_fields:
                    print(f"❌ Missing fields in history record: {missing_fields}")
                    return False
                
                print(f"Sample record: {json.dumps(first_record, indent=2, default=str)}")
                
                # Check if records are sorted by timestamp (newest first)
                if len(data) > 1:
                    timestamps = [record["timestamp"] for record in data]
                    sorted_timestamps = sorted(timestamps, reverse=True)
                    if timestamps == sorted_timestamps:
                        print("✅ History records properly sorted by timestamp")
                    else:
                        print("❌ History records not properly sorted")
                        return False
            
            print("✅ History endpoint working correctly")
            return True
            
        else:
            print(f"❌ History endpoint failed with status {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {error_data}")
            except:
                print(f"Error response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ History endpoint error: {str(e)}")
        return False

def test_history_endpoint_pagination():
    """Test history endpoint pagination"""
    print("\n=== Testing History Endpoint Pagination ===")
    
    try:
        # Test with limit parameter
        response = requests.get(f"{BASE_URL}/history?limit=5", timeout=10)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            if len(data) <= 5:
                print("✅ History pagination working correctly")
                return True
            else:
                print(f"❌ Returned {len(data)} records when limit was 5")
                return False
        else:
            print(f"❌ History pagination test failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ History pagination error: {str(e)}")
        return False

def test_gemini_api_integration():
    """Test if Gemini API integration is working by making a diagnosis request"""
    print("\n=== Testing Gemini API Integration ===")
    
    # Create a more realistic test case for skin condition
    test_image = create_test_image_base64()
    realistic_symptoms = "I noticed small red bumps on my forehead and cheeks that have been getting worse over the past week. Some have white heads and the area feels oily. I'm 25 years old and this started after I changed my skincare routine."
    
    payload = {
        "image_base64": test_image,
        "symptoms": realistic_symptoms
    }
    
    try:
        print("Testing Gemini API integration through diagnosis...")
        response = requests.post(
            f"{BASE_URL}/diagnose", 
            json=payload, 
            timeout=TIMEOUT,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            data = response.json()
            
            # Check if we got a meaningful response (not just default values)
            if (data["disease_name"] != "Unknown" and 
                data["description"] != "Unable to analyze" and
                len(data["recommendations"]) > 1):
                print("✅ Gemini API integration working - received detailed analysis")
                print(f"   Diagnosed: {data['disease_name']}")
                print(f"   Confidence: {data['confidence']}")
                return True
            else:
                print("❌ Gemini API may not be working - received default/fallback values")
                print(f"   Disease: {data['disease_name']}")
                print(f"   Description: {data['description']}")
                return False
                
        else:
            print(f"❌ Gemini API integration test failed with status {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Gemini API integration error: {str(e)}")
        return False

def run_all_tests():
    """Run all backend tests"""
    print("🧪 Starting Backend API Tests for Skin Disease Diagnosis App")
    print(f"Testing against: {BASE_URL}")
    print("=" * 60)
    
    results = {}
    
    # Test in order of priority
    results["health"] = test_health_endpoint()
    results["diagnose"] = test_diagnose_endpoint()
    results["diagnose_errors"] = test_diagnose_endpoint_error_handling()
    results["gemini_integration"] = test_gemini_api_integration()
    results["history"] = test_history_endpoint()
    results["history_pagination"] = test_history_endpoint_pagination()
    
    # Summary
    print("\n" + "=" * 60)
    print("🏁 TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for result in results.values() if result)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{test_name.replace('_', ' ').title()}: {status}")
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed!")
    else:
        print("⚠️  Some tests failed - check logs above for details")
    
    return results

if __name__ == "__main__":
    results = run_all_tests()