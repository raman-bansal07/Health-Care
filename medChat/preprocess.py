import json
from langchain.schema import Document

def load_and_preprocess(file_path):
    with open(file_path, 'r') as f:
        data = json.load(f)
    
    documents = []
    for disease, details in data.items():
        # Create a comprehensive text for each disease
        text = f"Disease: {disease}\n"
        text += f"Description: {details.get('description', 'N/A')}\n\n"
        
        # Add diagnostic criteria
        if 'diagnostic_criteria' in details:
            text += "Diagnostic Criteria:\n"
            for crit_type, crit_details in details['diagnostic_criteria'].items():
                text += f"  {crit_type}:\n"
                if isinstance(crit_details, dict):
                    for sub_type, sub_details in crit_details.items():
                        text += f"    {sub_type}: {', '.join(sub_details) if isinstance(sub_details, list) else sub_details}\n"
                else:
                    text += f"    {', '.join(crit_details) if isinstance(crit_details, list) else crit_details}\n"
            text += "\n"
        
        # Add other sections similarly
        sections = ['emergency_protocol', 'risk_stratification', 'severity', 
                   'precautions', 'age_specific_guidance', 'differential_diagnosis',
                   'post_event_instructions']
        
        for section in sections:
            if section in details:
                text += f"{section.replace('_', ' ').title()}:\n"
                if isinstance(details[section], dict):
                    for key, value in details[section].items():
                        text += f"  {key}: {', '.join(value) if isinstance(value, list) else value}\n"
                elif isinstance(details[section], list):
                    text += f"  {', '.join(details[section])}\n"
                else:
                    text += f"  {details[section]}\n"
                text += "\n"
        
        # Create a LangChain document
        metadata = {"disease": disease, "source": "medical_dataset"}
        documents.append(Document(page_content=text, metadata=metadata))
    
    return documents

if __name__ == "__main__":
    documents = load_and_preprocess("../dataset.json")
    print(f"Processed {len(documents)} diseases")