#!/usr/bin/env python3
"""
Test script for medChat integration
"""

import sys
import os

# Add medChat to path
sys.path.append('medChat')

def test_medical_chatbot():
    """Test the medical chatbot functionality"""
    print("🧪 Testing Medical Chatbot Integration")
    print("=" * 50)
    
    try:
        # Change to medChat directory for FAISS index access
        original_dir = os.getcwd()
        os.chdir('medChat')
        
        # Import and initialize the chatbot
        from medical_chatbot import MedicalChatbot
        chatbot = MedicalChatbot()
        
        # Test basic functionality
        print("✅ Medical chatbot initialized successfully")
        
        # Test a simple medical query
        test_query = "I have a fever and headache"
        print(f"\n🔍 Testing query: '{test_query}'")
        
        response = chatbot.answer_question(test_query)
        
        print(f"📝 Response: {response['answer'][:200]}...")
        print(f"📚 Sources: {response['sources']}")
        
        print("\n✅ Medical chatbot test completed successfully!")
        
        # Change back to original directory
        os.chdir(original_dir)
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing medical chatbot: {str(e)}")
        os.chdir(original_dir)
        return False

def test_backend_service():
    """Test the backend medical chatbot service"""
    print("\n🧪 Testing Backend Medical Chatbot Service")
    print("=" * 50)
    
    try:
        # Import the service
        sys.path.append('backend')
        from medical_chatbot_service import medical_chatbot_service
        
        # Test availability
        if medical_chatbot_service.is_available():
            print("✅ Medical chatbot service is available")
            
            # Test a simple query
            test_query = "Hello, I have a cough"
            print(f"\n🔍 Testing query: '{test_query}'")
            
            response = medical_chatbot_service.get_response(test_query)
            
            if response['success']:
                print(f"📝 Response: {response['response'][:200]}...")
                print(f"📚 Sources: {response.get('sources', [])}")
                print("✅ Backend service test completed successfully!")
                return True
            else:
                print(f"❌ Service returned error: {response.get('error', 'Unknown error')}")
                return False
        else:
            print("❌ Medical chatbot service is not available")
            return False
            
    except Exception as e:
        print(f"❌ Error testing backend service: {str(e)}")
        return False

def main():
    """Main test function"""
    print("🏥 Medical Chatbot Integration Test")
    print("=" * 60)
    
    # Test direct medical chatbot
    chatbot_test = test_medical_chatbot()
    
    # Test backend service
    service_test = test_backend_service()
    
    print("\n" + "=" * 60)
    print("📊 Test Results:")
    print(f"   Medical Chatbot: {'✅ PASS' if chatbot_test else '❌ FAIL'}")
    print(f"   Backend Service: {'✅ PASS' if service_test else '❌ FAIL'}")
    
    if chatbot_test and service_test:
        print("\n🎉 All tests passed! Your medChat integration is working correctly.")
        print("💡 You can now run: python run_chatbot.py")
    else:
        print("\n⚠️  Some tests failed. Please check the error messages above.")

if __name__ == "__main__":
    main()