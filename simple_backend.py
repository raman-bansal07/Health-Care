#!/usr/bin/env python3
"""
Simple medChat Backend - No Authentication Required
Direct integration with medChat system
"""

import os
import sys
from flask import Flask
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from datetime import datetime

# Add medChat to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'medChat'))

# Initialize Flask App
app = Flask(__name__)
app.config['SECRET_KEY'] = 'simple-medchat-key'

# Initialize CORS and Flask-SocketIO
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Import medChat system
try:
    # Change to medChat directory for FAISS index access
    original_dir = os.getcwd()
    medchat_dir = os.path.join(os.path.dirname(__file__), 'medChat')
    os.chdir(medchat_dir)
    
    from medical_chatbot import MedicalChatbot
    
    # Create a single medChat instance
    print("🤖 Creating medChat instance...")
    chatbot = MedicalChatbot()
    print("✅ medChat system initialized successfully")
    MEDCHAT_AVAILABLE = True
    
    # Change back to original directory
    os.chdir(original_dir)
    
except Exception as e:
    print(f"❌ Failed to initialize medChat system: {e}")
    MEDCHAT_AVAILABLE = False
    chatbot = None
    try:
        os.chdir(original_dir)
    except:
        pass

# Store active connections
active_connections = {}

@app.route('/')
def index():
    return "Simple medChat Backend is running!"

@app.route('/simple_chat.html')
def serve_chat():
    """Serve the simple chat page"""
    from flask import send_from_directory
    return send_from_directory('.', 'simple_chat.html')

@socketio.on('connect')
def handle_connect():
    """Handle client connection - no authentication required"""
    from flask import request
    session_id = request.sid
    print(f'🔌 Client {session_id} connected')
    
    # Store connection
    active_connections[session_id] = {
        'connected_at': datetime.now().isoformat()
    }
    
    print(f'👥 Active connections: {len(active_connections)}')
    
    # Send welcome message
    emit('connection_success', {'message': 'Connected to medChat server'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    from flask import request
    session_id = request.sid
    if session_id in active_connections:
        del active_connections[session_id]
    
    print(f'👋 Client {session_id} disconnected')
    print(f'👥 Active connections: {len(active_connections)}')

@socketio.on('user_input')
def handle_user_input(data):
    """Handle user input and generate medChat response"""
    from flask import request
    session_id = request.sid
    print(f'📨 Received message from {session_id}: {data}')
    
    try:
        # Extract message text
        if isinstance(data, dict):
            user_message = data.get('text', '').strip()
        else:
            user_message = str(data).strip()
        
        if not user_message:
            emit('error', {'message': 'Empty message received'})
            return
        
        print(f'💬 Processing message: "{user_message}"')
        
        # Check if medChat is available
        if not MEDCHAT_AVAILABLE or not chatbot:
            emit('bot_response', {
                'message': 'Sorry, the medical chatbot system is currently unavailable. Please try again later.',
                'sources': [],
                'type': 'error'
            })
            return
        
        # Process with medChat
        print(f'🤖 Sending to medChat...')
        response = chatbot.answer_question(user_message)
        print(f'✅ medChat response received')
        
        # Handle response format
        if isinstance(response, dict):
            bot_message = response.get('answer', 'I apologize, but I encountered an issue processing your request.')
            sources = response.get('sources', [])
        else:
            bot_message = str(response)
            sources = []
        
        print(f'📤 Sending response: {bot_message[:100]}...')
        
        # Send response to client
        emit('bot_response', {
            'message': bot_message,
            'sources': sources,
            'type': 'medchat'
        })
        
    except Exception as e:
        print(f'❌ Error processing message: {str(e)}')
        import traceback
        traceback.print_exc()
        
        emit('bot_response', {
            'message': 'I apologize, but I encountered an error while processing your request. Please try again.',
            'sources': [],
            'type': 'error'
        })

if __name__ == '__main__':
    print("🏥 Simple medChat Backend Starting...")
    print("=" * 50)
    print(f"🤖 medChat Available: {'✅ Yes' if MEDCHAT_AVAILABLE else '❌ No'}")
    print(f"🌐 Server: http://localhost:5001")
    print(f"💬 Chat Page: http://localhost:5001/simple_chat.html")
    print("=" * 50)
    
    try:
        socketio.run(app, host='0.0.0.0', port=5001, debug=True, allow_unsafe_werkzeug=True)
    except KeyboardInterrupt:
        print("\n👋 Shutting down medChat backend...")
    except Exception as e:
        print(f"❌ Error starting server: {e}")