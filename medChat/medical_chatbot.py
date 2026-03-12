from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.chains import RetrievalQA
from langchain_community.llms import HuggingFacePipeline
from langchain.prompts import PromptTemplate
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import torch
import os
import json
from datetime import datetime

class MedicalChatbot:
    def __init__(self):
        # Initialize embeddings and vector store
        self.embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
        self.vector_store = FAISS.load_local("medical_faiss_index", self.embeddings, allow_dangerous_deserialization=True)
        
        # Set up the QA chain
        self.setup_qa_chain()
        
        # Conversation state management
        self.conversation_state = {
            'stage': 'initial',  # initial, age_asked, symptoms_asked, vitals_asked, ready_for_diagnosis
            'user_age': None,
            'primary_symptom': None,
            'additional_symptoms': [],
            'vitals': {},
            'relevant_vitals': []
        }
        
        # Chat memory management
        self.chat_history_file = "chat_history.json"
        self.current_session = []
        self.chat_history = self.load_chat_history()
    
    def setup_qa_chain(self):
        # Use a simpler approach with direct retrieval
        self.retriever = self.vector_store.as_retriever(search_kwargs={"k": 3})
        
        # Define symptom categories and their relevant vitals
        self.symptom_vitals_map = {
            'fever': ['temperature'],
            'chest pain': ['heart_rate', 'spo2', 'ecg'],
            'shortness of breath': ['heart_rate', 'spo2', 'ecg'],
            'dizziness': ['heart_rate', 'spo2', 'ecg'],
            'headache': ['blood_pressure'],
            'fainting': ['blood_pressure'],
            'weakness': ['blood_pressure'],
            'palpitations': ['heart_rate', 'ecg'],
            'anxiety': ['heart_rate', 'ecg'],
            'low energy': ['spo2', 'pulse_rate'],
            'fatigue': ['spo2', 'pulse_rate']
        }
        
        # Common symptoms that indicate medical issues
        self.medical_symptoms = [
            'fever', 'headache', 'pain', 'ache', 'hurt', 'sick', 'nausea', 'vomit',
            'dizzy', 'weak', 'tired', 'fatigue', 'chest pain', 'shortness of breath',
            'cough', 'sore throat', 'stomach ache', 'back pain', 'joint pain',
            'rash', 'swelling', 'bleeding', 'palpitations', 'anxiety', 'depression'
        ]
    
    def load_chat_history(self):
        """Load previous chat history from file"""
        try:
            if os.path.exists(self.chat_history_file):
                with open(self.chat_history_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f"Could not load chat history: {e}")
        return []
    
    def save_chat_history(self):
        """Save current chat history to file"""
        try:
            with open(self.chat_history_file, 'w', encoding='utf-8') as f:
                json.dump(self.chat_history, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Could not save chat history: {e}")
    
    def add_to_history(self, user_message, bot_response, sources=None):
        """Add conversation to history"""
        entry = {
            'timestamp': datetime.now().isoformat(),
            'user': user_message,
            'bot': bot_response,
            'sources': sources or []
        }
        self.current_session.append(entry)
        
        # Save session when consultation is complete
        if self.conversation_state['stage'] == 'initial':
            if self.current_session:
                session_entry = {
                    'session_start': self.current_session[0]['timestamp'],
                    'session_end': datetime.now().isoformat(),
                    'conversation': self.current_session.copy()
                }
                self.chat_history.append(session_entry)
                self.save_chat_history()
                self.current_session = []
    
    def get_user_profile(self):
        """Extract user profile information from chat history"""
        profile = {
            'age': None,
            'recent_symptoms': [],
            'recent_conditions': []
        }
        
        if not self.chat_history:
            return profile
        
        # Look through recent sessions for user information
        for session in self.chat_history[-5:]:  # Check last 5 sessions
            for conv in session['conversation']:
                user_msg = conv['user'].lower()
                bot_msg = conv['bot']
                
                # Extract age - look for age in context
                import re
                # Look for age when bot asked for it
                if ('how old' in bot_msg.lower() or 'may I ask' in bot_msg.lower() or 'age' in bot_msg.lower()):
                    age_match = re.search(r'\b(\d{1,3})\b', conv['user'])
                    if age_match:
                        age = int(age_match.group(1))
                        if 1 <= age <= 120:
                            profile['age'] = age
                
                # Also look for age in bot responses (when we summarize)
                age_summary_match = re.search(r'Age: (\d{1,3}) years old', bot_msg)
                if age_summary_match:
                    age = int(age_summary_match.group(1))
                    if 1 <= age <= 120:
                        profile['age'] = age
                
                # Extract recent symptoms
                for symptom in self.medical_symptoms:
                    if symptom in user_msg:
                        if symptom not in profile['recent_symptoms']:
                            profile['recent_symptoms'].append(symptom)
                
                # Extract diagnosed conditions
                if 'Most likely condition:' in bot_msg:
                    condition_match = re.search(r'\*\*Most likely condition: ([^*]+)\*\*', bot_msg)
                    if condition_match:
                        condition = condition_match.group(1).strip()
                        if condition not in profile['recent_conditions']:
                            profile['recent_conditions'].append(condition)
        
        return profile
    
    def get_recent_consultations(self, limit=3):
        """Get recent consultation summaries"""
        if not self.chat_history:
            return "No previous consultations found."
        
        recent = self.chat_history[-limit:]
        summaries = []
        
        for i, session in enumerate(recent, 1):
            start_time = datetime.fromisoformat(session['session_start']).strftime("%Y-%m-%d %H:%M")
            
            # Find the primary symptom from the session
            primary_symptom = "General consultation"
            for conv in session['conversation']:
                if any(symptom in conv['user'].lower() for symptom in ['fever', 'headache', 'pain', 'sick', 'hurt']):
                    primary_symptom = conv['user'][:50] + "..."
                    break
            
            summaries.append(f"{i}. {start_time} - {primary_symptom}")
        
        return "📋 **Recent consultations:**\n" + "\n".join(summaries)
    
    def reset_conversation(self):
        """Reset conversation state for new consultation"""
        # Save current session before resetting
        if self.current_session:
            session_entry = {
                'session_start': self.current_session[0]['timestamp'],
                'session_end': datetime.now().isoformat(),
                'conversation': self.current_session.copy()
            }
            self.chat_history.append(session_entry)
            self.save_chat_history()
            self.current_session = []
        
        self.conversation_state = {
            'stage': 'initial',
            'user_age': None,
            'primary_symptom': None,
            'additional_symptoms': [],
            'vitals': {},
            'relevant_vitals': []
        }
    
    def detect_symptom(self, text):
        """Detect if the user is describing a symptom"""
        text_lower = text.lower()
        for symptom in self.medical_symptoms:
            if symptom in text_lower:
                return symptom
        return None
    
    def get_relevant_vitals(self, symptom):
        """Get relevant vital signs to ask for based on symptom"""
        for key_symptom, vitals in self.symptom_vitals_map.items():
            if key_symptom in symptom.lower():
                return vitals
        return []
    
    def extract_medical_info(self, doc_content):
        """Extract comprehensive structured medical information from document content"""
        info = {
            'description': '',
            'symptoms': [],
            'diagnostic_criteria': [],
            'emergency_protocol': [],
            'precautions': [],
            'severity': '',
            'age_specific': {},
            'risk_factors': [],
            'treatment': [],
            'differential_diagnosis': []
        }
        
        lines = doc_content.split('\n')
        current_section = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # Main sections
            if line.startswith('Description:'):
                info['description'] = line.replace('Description:', '').strip()
            elif 'Diagnostic Criteria:' in line:
                current_section = 'diagnostic_criteria'
            elif 'Emergency Protocol:' in line:
                current_section = 'emergency_protocol'
            elif 'Precautions:' in line:
                current_section = 'precautions'
            elif 'Age Specific Guidance:' in line or 'Age-Specific Guidance:' in line:
                current_section = 'age_specific'
            elif 'Risk Stratification:' in line:
                current_section = 'risk_factors'
            elif 'Severity:' in line:
                current_section = 'severity'
            elif 'Differential Diagnosis:' in line:
                current_section = 'differential_diagnosis'
            elif 'Post Event Instructions:' in line or 'Treatment:' in line:
                current_section = 'treatment'
            
            # Extract symptoms from diagnostic criteria
            elif line.startswith('must_have:') or line.startswith('common_associated:'):
                if current_section == 'diagnostic_criteria':
                    symptoms_text = line.split(':', 1)[1].strip()
                    # Clean up symptoms text and extract individual symptoms
                    symptoms_text = symptoms_text.replace('≥', '').replace('°C', '').replace('°F', '')
                    symptoms = [s.strip() for s in symptoms_text.split(',') if s.strip()]
                    info['symptoms'].extend(symptoms)
            
            # Extract information from subsections
            elif current_section and line.startswith('  '):
                cleaned_line = line.strip()
                
                if current_section == 'emergency_protocol':
                    info['emergency_protocol'].append(cleaned_line)
                elif current_section == 'precautions':
                    info['precautions'].append(cleaned_line)
                elif current_section == 'age_specific':
                    if 'children' in cleaned_line.lower():
                        info['age_specific']['children'] = cleaned_line
                    elif 'elderly' in cleaned_line.lower():
                        info['age_specific']['elderly'] = cleaned_line
                elif current_section == 'risk_factors':
                    info['risk_factors'].append(cleaned_line)
                elif current_section == 'severity':
                    info['severity'] += cleaned_line + ' '
                elif current_section == 'differential_diagnosis':
                    info['differential_diagnosis'].append(cleaned_line)
                elif current_section == 'treatment':
                    info['treatment'].append(cleaned_line)
            
            # Extract nested information
            elif current_section == 'diagnostic_criteria' and ':' in line:
                if 'atypical_presentations' in line:
                    # Extract atypical presentations
                    parts = line.split(':', 1)
                    if len(parts) > 1:
                        additional_symptoms = [s.strip() for s in parts[1].split(',') if s.strip()]
                        info['symptoms'].extend(additional_symptoms)
        
        # Clean up severity
        info['severity'] = info['severity'].strip()
        
        # Remove duplicates from symptoms
        info['symptoms'] = list(dict.fromkeys(info['symptoms']))  # Preserve order while removing duplicates
        
        return info
    
    def generate_final_diagnosis(self, docs):
        """Generate comprehensive final diagnosis and recommendations based on collected information"""
        diseases_info = []
        for doc in docs:
            disease_name = doc.metadata["disease"]
            medical_info = self.extract_medical_info(doc.page_content)
            diseases_info.append((disease_name, medical_info))
        
        response = []
        age = self.conversation_state['user_age']
        vitals = self.conversation_state['vitals']
        
        # Empathetic opening
        response.append("Thank you for providing all that information! 😊")
        response.append(f"Based on your symptoms and the details you've shared, here's my comprehensive assessment:\n")
        
        # Summary of provided information
        response.append("📊 **Information Summary:**")
        response.append(f"• Age: {age} years old")
        response.append(f"• Primary symptom: {self.conversation_state['primary_symptom'].title()}")
        if self.conversation_state['additional_symptoms']:
            response.append(f"• Additional symptoms: {', '.join(self.conversation_state['additional_symptoms']).title()}")
        if vitals:
            for vital, value in vitals.items():
                response.append(f"• {vital.replace('_', ' ').title()}: {value}")
        response.append("")
        
        # Most likely condition with complete information
        if diseases_info:
            primary_disease, primary_info = diseases_info[0]
            response.append(f"🎯 **Most Likely Condition: {primary_disease}**")
            response.append(f"📋 **Description:** {primary_info['description']}")
            
            # Complete symptom list
            if primary_info['symptoms']:
                response.append(f"\n🔍 **Common Symptoms of {primary_disease}:**")
                for symptom in primary_info['symptoms'][:8]:  # Show more symptoms
                    response.append(f"• {symptom}")
            
            # Age-specific advice
            if age:
                if int(age) < 18 and 'children' in primary_info['age_specific']:
                    response.append(f"\n👶 **For your age group (Under 18):** {primary_info['age_specific']['children']}")
                elif int(age) > 65 and 'elderly' in primary_info['age_specific']:
                    response.append(f"\n👴 **For your age group (Over 65):** {primary_info['age_specific']['elderly']}")
                elif 18 <= int(age) <= 65:
                    response.append(f"\n👨‍💼 **For adults (18-65):** Standard treatment protocols apply. Monitor symptoms closely.")
            
            # Complete recommendations
            response.append(f"\n💊 **My Detailed Recommendations for {primary_disease}:**")
            if primary_info['precautions']:
                for i, precaution in enumerate(primary_info['precautions'], 1):
                    response.append(f"{i}. {precaution}")
            else:
                response.append("• Rest and stay hydrated")
                response.append("• Monitor symptoms closely")
                response.append("• Avoid strenuous activities")
            
            # Emergency protocol - complete information
            if primary_info['emergency_protocol']:
                response.append(f"\n🚨 **URGENT - Seek Immediate Medical Care If You Experience:**")
                for i, protocol in enumerate(primary_info['emergency_protocol'], 1):
                    response.append(f"{i}. {protocol}")
            
            # Severity assessment
            if primary_info['severity']:
                response.append(f"\n⚖️ **Severity Assessment:** {primary_info['severity']}")
        
        # Complete alternative possibilities
        if len(diseases_info) > 1:
            response.append(f"\n🔄 **Other Possible Conditions to Consider:**")
            for i, (disease_name, info) in enumerate(diseases_info[1:3], 1):  # Show up to 2 alternatives
                response.append(f"\n**{i}. {disease_name}**")
                response.append(f"📋 {info['description']}")
                if info['symptoms']:
                    key_symptoms = ', '.join(info['symptoms'][:4])
                    response.append(f"🔍 Key symptoms: {key_symptoms}")
        
        # Next steps and follow-up
        response.append(f"\n📋 **Recommended Next Steps:**")
        response.append("1. **Consult a Healthcare Professional** - This assessment should be confirmed by a doctor")
        response.append("2. **Monitor Symptoms** - Keep track of any changes or new symptoms")
        response.append("3. **Follow Treatment Plan** - If diagnosed, follow your doctor's treatment recommendations")
        response.append("4. **Return if Symptoms Worsen** - Don't hesitate to seek immediate care if condition deteriorates")
        
        # When to seek immediate care
        response.append(f"\n🚨 **Seek Emergency Care Immediately If:**")
        response.append("• Difficulty breathing or shortness of breath")
        response.append("• Chest pain or pressure")
        response.append("• High fever (over 103°F/39.4°C)")
        response.append("• Severe dehydration")
        response.append("• Loss of consciousness or confusion")
        response.append("• Severe or worsening symptoms")
        
        # Professional disclaimer
        response.append(f"\n⚠️ **Important Medical Disclaimer:**")
        response.append("This is an AI-generated assessment based on the symptoms you've described. It is NOT a substitute for professional medical advice, diagnosis, or treatment. Always consult with a qualified healthcare provider for:")
        response.append("• Proper medical examination")
        response.append("• Accurate diagnosis")
        response.append("• Appropriate treatment plan")
        response.append("• Follow-up care")
        
        response.append(f"\n💙 **Take care of yourself, and I hope you feel better soon!**")
        
        return '\n'.join(response)

    def answer_question(self, question):
        question_lower = question.lower().strip()
        
        # Check if it's a non-medical question
        detected_symptom = self.detect_symptom(question)
        
        if not detected_symptom and self.conversation_state['stage'] == 'initial':
            # Handle non-medical questions normally
            if any(word in question_lower for word in ['hello', 'hi', 'hey', 'good morning', 'good evening']):
                profile = self.get_user_profile()
                greeting = "Hello! 😊 I'm your medical assistant."
                
                if profile['age']:
                    greeting += f" I remember you're {profile['age']} years old."
                
                if profile['recent_conditions']:
                    greeting += f" Last time we discussed {profile['recent_conditions'][-1]}."
                
                greeting += " How are you feeling today? If you have any symptoms or health concerns, I'm here to help!"
                
                response = {
                    "answer": greeting,
                    "sources": []
                }
                self.add_to_history(question, response["answer"], response["sources"])
                return response
            elif any(word in question_lower for word in ['history', 'previous', 'past', 'recent consultations']):
                response = {
                    "answer": self.get_recent_consultations(),
                    "sources": []
                }
                self.add_to_history(question, response["answer"], response["sources"])
                return response
            elif any(word in question_lower for word in ['age', 'old', 'my age']):
                profile = self.get_user_profile()
                if profile['age']:
                    response = {
                        "answer": f"I remember you told me you're {profile['age']} years old! 😊 Is there anything health-related I can help you with today?",
                        "sources": []
                    }
                else:
                    response = {
                        "answer": "I don't have your age in my records yet. If you'd like to share it, it helps me provide more accurate medical guidance! 😊",
                        "sources": []
                    }
                self.add_to_history(question, response["answer"], response["sources"])
                return response
            elif any(word in question_lower for word in ['thank', 'thanks']):
                response = {
                    "answer": "You're very welcome! 😊 I'm always here to help with any health concerns. Take care!",
                    "sources": []
                }
                self.add_to_history(question, response["answer"], response["sources"])
                return response
            elif 'how are you' in question_lower:
                response = {
                    "answer": "I'm doing well, thank you for asking! 😊 More importantly, how are you feeling? Is there anything health-related I can help you with?",
                    "sources": []
                }
                self.add_to_history(question, response["answer"], response["sources"])
                return response
            else:
                # Try to get medical information for non-symptom questions
                docs = self.retriever.get_relevant_documents(question)
                if docs:
                    sources = [doc.metadata["disease"] for doc in docs]
                    info = self.extract_medical_info(docs[0].page_content)
                    return {
                        "answer": f"Here's what I found about that:\n\n**{docs[0].metadata['disease']}**\n📋 {info['description']}\n\n💡 If you have specific symptoms, I'd be happy to help assess them step by step!",
                        "sources": sources
                    }
                else:
                    return {
                        "answer": "I'd be happy to help! However, I specialize in medical questions. If you're experiencing any symptoms or have health concerns, please let me know and I'll guide you through a proper assessment. 😊",
                        "sources": []
                    }
        
        # Handle medical conversation flow
        if self.conversation_state['stage'] == 'initial' and detected_symptom:
            # First symptom mentioned - start medical consultation
            self.conversation_state['primary_symptom'] = detected_symptom
            
            # Check if we already know the user's age
            profile = self.get_user_profile()
            
            # Empathetic response based on symptom
            empathy_responses = {
                'fever': "Oh no! Having a fever can be quite uncomfortable 😟",
                'headache': "I'm sorry to hear you're dealing with a headache 😟",
                'pain': "That sounds really uncomfortable 😟",
                'chest pain': "Chest pain can be concerning 😟",
                'shortness of breath': "Difficulty breathing must be very worrying 😟"
            }
            
            empathy = empathy_responses.get(detected_symptom, f"I'm sorry you're not feeling well 😟")
            
            if profile['age']:
                # We know the age, skip to symptoms
                self.conversation_state['user_age'] = profile['age']
                self.conversation_state['stage'] = 'symptoms_asked'
                
                return {
                    "answer": f"{empathy} I'd like to help you figure out what might be going on.\n\nI remember you're {profile['age']} years old. Besides the {detected_symptom}, are you experiencing any other symptoms? \n\nFor example: nausea, dizziness, fatigue, body aches, or anything else that feels unusual? Please describe them. 🤔",
                    "sources": []
                }
            else:
                # Ask for age
                self.conversation_state['stage'] = 'age_asked'
                
                return {
                    "answer": f"{empathy} I'd like to help you figure out what might be going on.\n\nFirst, may I ask how old you are? This helps me provide more accurate guidance. 🤔",
                    "sources": []
                }
        
        elif self.conversation_state['stage'] == 'age_asked':
            # Check if we already know the age from previous conversations
            profile = self.get_user_profile()
            
            # Extract age from response
            import re
            age_match = re.search(r'\b(\d{1,3})\b', question)
            if age_match:
                age = int(age_match.group(1))
                if 1 <= age <= 120:  # Reasonable age range
                    self.conversation_state['user_age'] = age
                    self.conversation_state['stage'] = 'symptoms_asked'
                    
                    return {
                        "answer": f"Thank you! Now, besides the {self.conversation_state['primary_symptom']}, are you experiencing any other symptoms? \n\nFor example: nausea, dizziness, fatigue, body aches, or anything else that feels unusual? Please describe them. 🤔",
                        "sources": []
                    }
            elif profile['age'] and any(word in question_lower for word in ['same', 'yes', 'correct', 'right']):
                # User confirmed the age we remember
                self.conversation_state['user_age'] = profile['age']
                self.conversation_state['stage'] = 'symptoms_asked'
                
                return {
                    "answer": f"Great! Now, besides the {self.conversation_state['primary_symptom']}, are you experiencing any other symptoms? \n\nFor example: nausea, dizziness, fatigue, body aches, or anything else that feels unusual? Please describe them. 🤔",
                    "sources": []
                }
            
            return {
                "answer": "I didn't catch your age clearly. Could you please tell me how old you are? Just the number is fine. 😊",
                "sources": []
            }
        
        elif self.conversation_state['stage'] == 'symptoms_asked':
            # Collect additional symptoms
            additional_symptoms = []
            for symptom in self.medical_symptoms:
                if symptom in question_lower and symptom != self.conversation_state['primary_symptom']:
                    additional_symptoms.append(symptom)
            
            self.conversation_state['additional_symptoms'] = additional_symptoms
            self.conversation_state['stage'] = 'vitals_asked'
            
            # Determine relevant vitals to ask for
            all_symptoms = [self.conversation_state['primary_symptom']] + additional_symptoms
            relevant_vitals = set()
            for symptom in all_symptoms:
                relevant_vitals.update(self.get_relevant_vitals(symptom))
            
            self.conversation_state['relevant_vitals'] = list(relevant_vitals)
            
            if relevant_vitals:
                vital_questions = {
                    'temperature': "What's your current temperature (if you've measured it)?",
                    'heart_rate': "Do you know your current heart rate or pulse?",
                    'spo2': "Have you checked your oxygen saturation (SpO₂)?",
                    'blood_pressure': "Do you know your blood pressure reading?",
                    'ecg': "Have you had an ECG done recently?",
                    'pulse_rate': "Can you feel your pulse? Is it fast, slow, or normal?"
                }
                
                questions_to_ask = [vital_questions[vital] for vital in relevant_vitals if vital in vital_questions]
                
                return {
                    "answer": f"I see, thank you for that information. Now, to better assess your condition, I'd like to know about some vital signs:\n\n" + "\n".join([f"• {q}" for q in questions_to_ask[:3]]) + "\n\nPlease share whatever information you have available. If you haven't measured something, just let me know! 📊",
                    "sources": []
                }
            else:
                # Skip vitals if none are relevant
                self.conversation_state['stage'] = 'ready_for_diagnosis'
                return self.provide_diagnosis()
        
        elif self.conversation_state['stage'] == 'vitals_asked':
            # Extract vital signs from response
            import re
            
            # Extract temperature
            temp_match = re.search(r'(\d{2,3}(?:\.\d)?)\s*(?:°?[cf]|degrees?)', question_lower)
            if temp_match:
                self.conversation_state['vitals']['temperature'] = temp_match.group(1)
            
            # Extract heart rate
            hr_match = re.search(r'(\d{2,3})\s*(?:bpm|beats)', question_lower)
            if hr_match:
                self.conversation_state['vitals']['heart_rate'] = hr_match.group(1)
            
            # Extract blood pressure
            bp_match = re.search(r'(\d{2,3})/(\d{2,3})', question)
            if bp_match:
                self.conversation_state['vitals']['blood_pressure'] = f"{bp_match.group(1)}/{bp_match.group(2)}"
            
            self.conversation_state['stage'] = 'ready_for_diagnosis'
            return self.provide_diagnosis()
        
        elif self.conversation_state['stage'] == 'ready_for_diagnosis':
            # Already provided diagnosis, handle follow-up questions
            if 'thank' in question_lower:
                self.reset_conversation()
                return {
                    "answer": "You're very welcome! 😊 I hope you feel better soon. Remember to consult with a healthcare professional if symptoms persist or worsen. Take care! \n\nFeel free to ask if you have any other health concerns.",
                    "sources": []
                }
            else:
                # Handle follow-up questions about the diagnosis
                docs = self.retriever.get_relevant_documents(question)
                if docs:
                    info = self.extract_medical_info(docs[0].page_content)
                    return {
                        "answer": f"Regarding your question: {info['description'][:200]}...\n\n💡 For more detailed information, I recommend discussing this with your healthcare provider.",
                        "sources": [docs[0].metadata["disease"]]
                    }
        
        # Fallback
        return {
            "answer": "I'm not sure I understood that correctly. Could you please rephrase your question? If you're experiencing symptoms, I'd be happy to help assess them step by step! 😊",
            "sources": []
        }
    
    def provide_diagnosis(self):
        """Provide diagnosis based on collected information"""
        # Search for relevant conditions
        search_query = f"{self.conversation_state['primary_symptom']} {' '.join(self.conversation_state['additional_symptoms'])}"
        docs = self.retriever.get_relevant_documents(search_query)
        
        if not docs:
            return {
                "answer": "I'm having trouble finding specific information about your symptoms in my database. I recommend consulting with a healthcare professional for proper evaluation. 😊",
                "sources": []
            }
        
        sources = [doc.metadata["disease"] for doc in docs]
        diagnosis = self.generate_final_diagnosis(docs)
        
        # Reset for next consultation
        self.reset_conversation()
        
        return {
            "answer": diagnosis,
            "sources": sources
        }


if __name__ == "__main__":
    print("🏥 Medical AI Assistant Initializing...")
    chatbot = MedicalChatbot()
    
    print("\n" + "="*60)
    print("👨‍⚕️ DR. AI - YOUR PERSONAL MEDICAL ASSISTANT")
    print("="*60)
    print("💬 Hello! I'm here to help with your health concerns")
    print("🩺 I'll ask you some questions to better understand your symptoms")
    print("💡 Examples: 'I have a fever', 'I'm feeling dizzy', 'My head hurts'")
    print("📋 Type 'history' to see your recent consultations")
    print("⚠️  Important: This is for guidance only - always consult a real doctor")
    print("🚪 Type 'exit' to quit, 'reset' to start a new consultation")
    print("="*60)
    
    while True:
        try:
            question = input("\n💬 You: ").strip()
            
            if question.lower() in ['exit', 'quit', 'bye']:
                print("\n👋 Thank you for using Dr. AI. Take care and stay healthy!")
                break
            
            if question.lower() == 'reset':
                chatbot.reset_conversation()
                print("\n🔄 Starting a new consultation. How can I help you today?")
                continue
            
            if not question:
                print("❓ Please tell me how you're feeling or ask a question.")
                continue
            
            response = chatbot.answer_question(question)
            
            # Add to history if not already added in the method
            if not any(entry['user'] == question for entry in chatbot.current_session[-1:]):
                chatbot.add_to_history(question, response["answer"], response["sources"])
            
            print(f"\n👨‍⚕️ Dr. AI: {response['answer']}")
            
            if response["sources"]:
                print(f"\n📚 Medical references: {', '.join(response['sources'])}")
            
        except KeyboardInterrupt:
            print("\n\n👋 Take care! Remember to consult a healthcare professional if needed.")
            break
        except Exception as e:
            print(f"\n❌ I apologize, something went wrong: {str(e)}")
            print("Please try again or type 'reset' to start over.")