#!/usr/bin/env python3
"""
Test script to verify the medical chatbot integration
"""

import sys
import os
sys.path.append('backend')
sys.path.append('medChat')

def test_medical_chatbot_service():
    """Test the medical chatbot service"""
    print("🧪 Testing Medical Chatbot Service Integration...")
    
    try:
        from backend.medical_chatbot_service import medical_chatbot_service
        
        # Test if service is available
        if medical_chatbot_service.is_available():
            print("✅ Medical Chatbot Service is available")
            
            # Test a simple query
            response = medical_chatbot_service.get_response("I have a fever")
            
            if response['success']:
                print("✅ Medical Chatbot responded successfully")
                print(f"📝 Response: {response['response'][:100]}...")
                print(f"📚 Sources: {response.get('sources', [])}")
            else:
                print(f"❌ Medical Chatbot failed: {response.get('error', 'Unknown error')}")
                
        else:
            print("❌ Medical Chatbot Service is not available")
            
    except Exception as e:
        print(f"❌ Error testing Medical Chatbot Service: {str(e)}")

def test_backend_imports():
    """Test if backend can import the medical chatbot service"""
    print("\n🧪 Testing Backend Imports...")
    
    try:
        # Test database service
        from backend.database_service import database_service
        print("✅ Database service imported successfully")
        
        # Test medical chatbot service
        from backend.medical_chatbot_service import medical_chatbot_service
        print("✅ Medical chatbot service imported successfully")
        
        # Test models
        from backend.models import db
        print("✅ Models imported successfully")
        
    except Exception as e:
        print(f"❌ Error importing backend modules: {str(e)}")

def test_file_structure():
    """Test if all required files exist"""
    print("\n🧪 Testing File Structure...")
    
    required_files = [
        'backend/app.py',
        'backend/medical_chatbot_service.py',
        'medChat/medical_chatbot.py',
        'medChat/medical_faiss_index/index.pkl',
        'frontend/chat.html',
        'frontend/assets/js/chat.js'
    ]
    
    for file_path in required_files:
        if os.path.exists(file_path):
            print(f"✅ {file_path} exists")
        else:
            print(f"❌ {file_path} missing")

if __name__ == "__main__":
    print("🏥 Medical Chatbot Integration Test")
    print("=" * 50)
    
    test_file_structure()
    test_backend_imports()
    test_medical_chatbot_service()
    
    print("\n" + "=" * 50)
    print("🏁 Integration test completed!")
    print("\n📋 Next Steps:")
    print("1. Start your backend server: cd backend && python app.py")
    print("2. Open frontend/chat.html in your browser")
    print("3. Login and test the medical chatbot!")