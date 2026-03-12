#!/usr/bin/env python3
"""
Medical Chatbot Runner
This script starts the medical chatbot application with the medChat system.
"""

import os
import sys
import subprocess

def check_dependencies():
    """Check if required dependencies are installed"""
    print("🔍 Checking dependencies...")
    
    # Check backend dependencies
    try:
        import flask
        import flask_socketio
        import flask_cors
        import flask_sqlalchemy
        import flask_mail
        import bcrypt
        import jwt
        from dotenv import load_dotenv
        print("✅ Backend dependencies are installed")
    except ImportError as e:
        print(f"❌ Missing backend dependency: {e}")
        print("💡 Run: pip install -r requirements.txt")
        return False
    
    # Check medChat dependencies
    try:
        sys.path.append('medChat')
        sys.path.append('backend')
        from medical_chatbot import MedicalChatbot
        print("✅ MedChat dependencies are installed")
    except ImportError as e:
        print(f"❌ Missing medChat dependency: {e}")
        print("💡 Run: pip install -r medChat/requirements.txt")
        return False
    
    return True

def check_vector_store():
    """Check if FAISS vector store exists"""
    print("🔍 Checking FAISS vector store...")
    
    faiss_path = os.path.join("medChat", "medical_faiss_index")
    if os.path.exists(faiss_path):
        print("✅ FAISS vector store found")
        return True
    else:
        print("❌ FAISS vector store not found")
        print("💡 Creating vector store...")
        try:
            original_dir = os.getcwd()
            os.chdir("medChat")
            subprocess.run([sys.executable, "vector_store.py"], check=True)
            os.chdir(original_dir)
            print("✅ FAISS vector store created successfully")
            return True
        except subprocess.CalledProcessError:
            print("❌ Failed to create vector store")
            os.chdir(original_dir)
            return False

def start_backend():
    """Start the Flask backend server"""
    print("🚀 Starting Medical Chatbot Backend...")
    print("📍 Server will be available at: http://localhost:5001")
    print("🌐 Frontend will be available at: http://localhost:5001/frontend/chat.html")
    print("=" * 60)
    
    try:
        original_dir = os.getcwd()
        os.chdir("backend")
        subprocess.run([sys.executable, "app.py"], check=True)
    except KeyboardInterrupt:
        print("\n👋 Shutting down Medical Chatbot...")
    except subprocess.CalledProcessError as e:
        print(f"❌ Error starting backend: {e}")
    finally:
        os.chdir(original_dir)

def main():
    """Main function to run the medical chatbot"""
    print("🏥 Medical Chatbot Startup")
    print("=" * 40)
    
    # Check if we're in the right directory
    if not os.path.exists("backend/app.py"):
        print("❌ Please run this script from the project root directory")
        return
    
    # Check dependencies
    if not check_dependencies():
        return
    
    # Check vector store
    if not check_vector_store():
        return
    
    print("✅ All checks passed! Starting the medical chatbot...")
    print()
    
    # Start the backend
    start_backend()

if __name__ == "__main__":
    main()