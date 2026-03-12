"""
Database service layer using SQLAlchemy for Kare Healthcare Assistant
"""

from models import db, User, UserSession, Conversation, VitalSigns, MedicalHistory, WearableDevice, DeviceData
from sqlalchemy.exc import IntegrityError
from sqlalchemy import desc, and_, func
from datetime import datetime, date, timedelta
import json

class DatabaseService:
    """Service class for database operations using SQLAlchemy"""
    
    # User management methods
    @staticmethod
    def create_user(email, password, name, phone=None, date_of_birth=None, gender=None, **kwargs):
        """Create a new user with comprehensive health profile"""
        try:
            # Parse date_of_birth if it's a string
            if isinstance(date_of_birth, str):
                try:
                    date_of_birth = datetime.strptime(date_of_birth, '%Y-%m-%d').date()
                except ValueError:
                    date_of_birth = None
            
            # Extract health profile data from kwargs
            health_profile = {}
            
            # Handle metadata if provided
            metadata = kwargs.get('metadata', {})
            if metadata:
                # Extract health information
                health_profile.update({
                    'height': metadata.get('height'),
                    'weight': metadata.get('weight'),
                    'blood_type': metadata.get('blood_type'),
                    'allergies': metadata.get('allergies'),
                    'current_medications': metadata.get('medications'),
                    'medical_conditions': metadata.get('medical_conditions')
                })
                
                # Extract emergency contact
                emergency_contact = metadata.get('emergency_contact', {})
                if emergency_contact:
                    health_profile.update({
                        'emergency_contact_name': emergency_contact.get('name'),
                        'emergency_contact_relationship': emergency_contact.get('relationship'),
                        'emergency_contact_phone': emergency_contact.get('phone')
                    })
                
                # Extract preferences
                preferences = metadata.get('preferences', {})
                if preferences:
                    health_profile.update({
                        'marketing_emails_consent': preferences.get('marketing_emails', False),
                        'sms_notifications_consent': preferences.get('sms_notifications', False)
                    })
            
            # Also handle direct kwargs (for backward compatibility)
            for key in ['height', 'weight', 'blood_type', 'allergies', 'current_medications', 
                       'medical_conditions', 'emergency_contact_name', 'emergency_contact_relationship',
                       'emergency_contact_phone', 'marketing_emails_consent', 'sms_notifications_consent']:
                if key in kwargs:
                    health_profile[key] = kwargs[key]
            
            user = User(
                email=email,
                password=password,
                name=name,
                phone=phone,
                date_of_birth=date_of_birth,
                gender=gender,
                **health_profile
            )
            
            db.session.add(user)
            db.session.commit()
            
            return user.to_dict(), None
            
        except IntegrityError:
            db.session.rollback()
            return None, "User already exists"
        except Exception as e:
            db.session.rollback()
            return None, str(e)
    
    @staticmethod
    def authenticate_user(email, password):
        """Authenticate user with email and password"""
        try:
            user = User.query.filter_by(email=email.lower().strip(), is_active=True).first()
            
            if not user or not user.check_password(password):
                return None, "Invalid credentials"
            
            return user.to_dict(), None
            
        except Exception as e:
            return None, str(e)
    
    @staticmethod
    def get_user_by_email(email):
        """Get user by email"""
        try:
            user = User.query.filter_by(email=email.lower().strip(), is_active=True).first()
            
            if user:
                return user.to_dict(), None
            return None, "User not found"
            
        except Exception as e:
            return None, str(e)
    
    @staticmethod
    def get_user_by_id(user_id):
        """Get user by ID"""
        try:
            user = User.query.filter_by(id=user_id, is_active=True).first()
            
            if user:
                return user.to_dict(), None
            return None, "User not found"
            
        except Exception as e:
            return None, str(e)
    
    @staticmethod
    def update_user(user_id, **kwargs):
        """Update user information"""
        try:
            user = User.query.filter_by(id=user_id, is_active=True).first()
            
            if not user:
                return None, "User not found"
            
            # Update allowed fields
            allowed_fields = ['name', 'phone', 'date_of_birth', 'gender', 'email']
            updated = False
            
            for field, value in kwargs.items():
                if field in allowed_fields and value is not None:
                    if field == 'date_of_birth' and isinstance(value, str):
                        try:
                            value = datetime.strptime(value, '%Y-%m-%d').date()
                        except ValueError:
                            continue
                    elif field == 'email':
                        # Validate email format and check for uniqueness
                        value = value.lower().strip()
                        if not value or '@' not in value:
                            continue
                        
                        # Check if email is already taken by another user
                        existing_user = User.query.filter_by(email=value, is_active=True).first()
                        if existing_user and existing_user.id != user_id:
                            return None, "Email address is already in use"
                    
                    setattr(user, field, value)
                    updated = True
            
            if updated:
                user.updated_at = datetime.utcnow()
                db.session.commit()
                return user.to_dict(), None
            
            return None, "No valid fields to update"
            
        except Exception as e:
            db.session.rollback()
            return None, str(e)
    
    @staticmethod
    def update_user_password(user_id, new_password):
        """Update user password"""
        try:
            user = User.query.filter_by(id=user_id, is_active=True).first()
            
            if not user:
                return False, "User not found"
            
            # Update password
            user.set_password(new_password)
            user.updated_at = datetime.utcnow()
            
            db.session.commit()
            return True, None
            
        except Exception as e:
            db.session.rollback()
            return False, str(e)
    
    @staticmethod
    def link_device_to_user(user_id, device_id):
        """Link a wearable device to a user"""
        try:
            # Check if device is already linked to another user
            existing_user = User.query.filter_by(linked_device_id=device_id, is_active=True).first()
            if existing_user and existing_user.id != user_id:
                return None, "Device is already linked to another user"
            
            # Get the user
            user = User.query.filter_by(id=user_id, is_active=True).first()
            if not user:
                return None, "User not found"
            
            # Link device to user
            user.linked_device_id = device_id
            user.device_linked_at = datetime.utcnow()
            
            db.session.commit()
            
            return {
                'device_id': device_id,
                'device_type': 'ESP32',
                'linked_at': user.device_linked_at.isoformat()
            }, None
            
        except Exception as e:
            db.session.rollback()
            return None, str(e)
    
    @staticmethod
    def unlink_device_from_user(user_id):
        """Unlink a wearable device from a user"""
        try:
            user = User.query.filter_by(id=user_id, is_active=True).first()
            if not user:
                return None, "User not found"
            
            if not user.linked_device_id:
                return None, "No device linked to this user"
            
            user.linked_device_id = None
            user.device_linked_at = None
            
            db.session.commit()
            
            return True, None
            
        except Exception as e:
            db.session.rollback()
            return None, str(e)
    
    @staticmethod
    def get_user_device_info(user_id):
        """Get device information for a user"""
        try:
            user = User.query.filter_by(id=user_id, is_active=True).first()
            if not user:
                return None, "User not found"
            
            if not user.linked_device_id:
                return None, "No device linked"
            
            return {
                'device_id': user.linked_device_id,
                'device_type': 'ESP32',
                'linked_at': user.device_linked_at.isoformat() if user.device_linked_at else None
            }, None
            
        except Exception as e:
            return None, str(e)
    
    @staticmethod
    def get_latest_device_data(user_id):
        """Get the most recent device data for a user"""
        try:
            user = User.query.filter_by(id=user_id, is_active=True).first()
            if not user:
                return None, "User not found"
            
            if not user.linked_device_id:
                return None, "No device linked"
            
            # For now, return mock data since we don't have actual device data
            # In a real implementation, this would query the DeviceData table
            return {
                'device_id': user.linked_device_id,
                'timestamp': datetime.utcnow().isoformat(),
                'temperature_c': None,
                'heart_rate_bpm': None,
                'spo2_percent': None,
                'ecg_data': []
            }, None
            
        except Exception as e:
            return None, str(e)
    
    @staticmethod
    def get_device_data_for_user(user_id, hours=24):
        """Get device data for a user for the last N hours"""
        try:
            user = User.query.filter_by(id=user_id, is_active=True).first()
            if not user:
                return None, "User not found"
            
            if not user.linked_device_id:
                return None, "No device linked"
            
            # For now, return empty data structure
            # In a real implementation, this would query the DeviceData table
            return {
                'timestamps': [],
                'heart_rate': [],
                'spo2': [],
                'temperature': [],
                'ecg_data': []
            }, None
            
        except Exception as e:
            return None, str(e)
    
    # Conversation management methods
    @staticmethod
    def save_conversation_message(user_id, conversation_id, message_role, message_content, message_type='text', metadata=None):
        """Save a conversation message"""
        try:
            conversation = Conversation(
                user_id=user_id,
                conversation_id=conversation_id,
                message_role=message_role,
                message_content=message_content,
                message_type=message_type
            )
            
            if metadata:
                # Store metadata as JSON in the message content if needed
                if isinstance(message_content, str):
                    conversation.message_content = message_content
                
            db.session.add(conversation)
            db.session.commit()
            return conversation.id, None
            
        except Exception as e:
            db.session.rollback()
            return None, str(e)
    
    @staticmethod
    def get_conversation_history(user_id, conversation_id='default', limit=50):
        """Get conversation history for a user"""
        try:
            conversations = Conversation.query.filter_by(
                user_id=user_id,
                conversation_id=conversation_id
            ).order_by(Conversation.created_at.desc()).limit(limit).all()
            
            history = []
            for conv in reversed(conversations):  # Reverse to get chronological order
                history.append({
                    'id': conv.id,
                    'role': conv.message_role,
                    'content': conv.get_content(),
                    'type': conv.message_type,
                    'created_at': conv.created_at.isoformat()
                })
            
            return history, None
            
        except Exception as e:
            return [], str(e)
    
    @staticmethod
    def clear_conversation_history(user_id, conversation_id='default'):
        """Clear conversation history for a user"""
        try:
            deleted_count = Conversation.query.filter_by(
                user_id=user_id,
                conversation_id=conversation_id
            ).delete()
            
            db.session.commit()
            return deleted_count, None
            
        except Exception as e:
            db.session.rollback()
            return 0, str(e)
    
    @staticmethod
    def get_conversation_count(user_id):
        """Get total conversation count for a user"""
        try:
            count = Conversation.query.filter_by(user_id=user_id).count()
            return count, None
            
        except Exception as e:
            return 0, str(e)
    
    @staticmethod
    def get_recent_conversations(user_id, limit=5):
        """Get recent conversation summaries"""
        try:
            # Get recent conversations grouped by conversation_id
            recent = db.session.query(Conversation).filter_by(
                user_id=user_id
            ).order_by(Conversation.created_at.desc()).limit(limit * 2).all()
            
            conversations = []
            seen_conv_ids = set()
            
            for conv in recent:
                if conv.conversation_id not in seen_conv_ids:
                    conversations.append({
                        'conversation_id': conv.conversation_id,
                        'last_message': conv.get_content()[:100] + '...' if len(conv.get_content()) > 100 else conv.get_content(),
                        'created_at': conv.created_at.isoformat()
                    })
                    seen_conv_ids.add(conv.conversation_id)
                    
                    if len(conversations) >= limit:
                        break
            
            return conversations, None
            
        except Exception as e:
            return [], str(e)

# Create database service instance
database_service = DatabaseService()