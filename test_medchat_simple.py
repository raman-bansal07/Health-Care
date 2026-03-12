#!/usr/bin/env python3
"""
Simple test to check if medChat is working
"""

import os
import sys

# Add medChat to path
sys.path.append('medChat')

def test_medchat():
    print("🧪 Testing medChat system...")
    
    try:
        # Change to medChat directory
        original_dir = os.getcwd()
        os.chdir('medChat')
        
        # Import and create instance
        sys.path.append(os.getcwd())  # Add current directory to path
        from medical_chatbot import MedicalChatbot
        print("✅ medChat imported successfully")
        
        # Create instance
        chatbot = MedicalChatbot()
        print("✅ medChat instance created successfully")
        
        # Test simple question
        print("🤖 Testing with 'hi'...")
        response = chatbot.answer_question("hi")
        print(f"✅ Response received: {response}")
        
        # Change back
        os.chdir(original_dir)
        
        return True
        
    except Exception as e:
        print(f"❌ medChat test failed: {e}")
        import traceback
        traceback.print_exc()
        os.chdir(original_dir)
        return False

if __name__ == "__main__":
    test_medchat()