from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from preprocess import load_and_preprocess
import os

def create_vector_store():
    # Load and preprocess documents
    documents = load_and_preprocess("../dataset.json")
    
    # Initialize embeddings
    model_name = "all-MiniLM-L6-v2"
    embeddings = HuggingFaceEmbeddings(model_name=model_name)
    
    # Create and save vector store
    vector_store = FAISS.from_documents(documents, embeddings)
    vector_store.save_local("medical_faiss_index")
    print("Vector store created and saved successfully")

if __name__ == "__main__":
    create_vector_store()