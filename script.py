import os
from pathlib import Path

root = Path('ai-email-assistant')
backend_app = root / 'backend' / 'app'
backend_app.mkdir(parents=True, exist_ok=True)

postgre_models = '''
from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import JSONB

Base = declarative_base()

class SupportEmail(Base):
    __tablename__ = 'support_emails'
    id = Column(Integer, primary_key=True, index=True)
    sender = Column(String, index=True)
    subject = Column(String)
    body = Column(Text)
    received_at = Column(DateTime)
    sentiment = Column(String)
    priority = Column(String)
    contact_info = Column(JSONB)  # e.g., {"phones":[], "alt_emails":[]}
    ai_response = Column(Text)
    status = Column(String, default='pending')  # pending, resolved
'''
(backend_app / 'models.py').write_text(postgre_models.strip())

# Setup database.py for async connection
database_py = '''
from databases import Database
from sqlalchemy import create_engine, MetaData
from sqlalchemy.orm import sessionmaker
import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/support_emails_db")

database = Database(DATABASE_URL)
engine = create_engine(DATABASE_URL)
metadata = MetaData()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
'''
(backend_app / 'database.py').write_text(database_py.strip())

# Email service with Gmail API stubs
email_service_code = '''
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
import base64

# Gmail API Scopes
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

# Placeholder for credential loading
def get_gmail_service():
    creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    service = build('gmail', 'v1', credentials=creds)
    return service

# Fetch and filter support emails

def fetch_support_emails():
    service = get_gmail_service()
    filter_keywords = ['Support', 'Query', 'Request', 'Help']
    query = ' OR '.join([f"subject:{kw}" for kw in filter_keywords])
    result = service.users().messages().list(userId='me', q=query).execute()
    messages = result.get('messages', [])

    emails = []
    for msg in messages:
        msg_data = service.users().messages().get(userId='me', id=msg['id']).execute()
        payload = msg_data['payload']
        headers = payload['headers']

        subject = next(header['value'] for header in headers if header['name'] == 'Subject')
        sender = next(header['value'] for header in headers if header['name'] == 'From')
        date = next(header['value'] for header in headers if header['name'] == 'Date')

        body = ''
        parts = payload.get('parts', [])
        for part in parts:
            if part['mimeType'] == 'text/plain':
                data = part['body']['data']
                body = base64.urlsafe_b64decode(data).decode('utf-8')
                break

        emails.append({'sender': sender, 'subject': subject, 'body': body, 'date': date})
    return emails
'''
(backend_app / 'email_service.py').write_text(email_service_code.strip())

# NLP service with sentiment + priority + extraction + response generation
nlp_service_code = '''
import re
from transformers import pipeline
import openai
import os

openai.api_key = os.getenv("OPENAI_API_KEY")

sentiment_pipeline = pipeline('sentiment-analysis')

urgent_keywords = ['immediately', 'critical', 'urgent', 'cannot access', 'asap', 'important']

phone_regex = re.compile(r'(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}')
email_regex = re.compile(r'[a-zA-Z0-9+._%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')

def analyze_email_priority_and_sentiment(email_body):
    sentiment_result = sentiment_pipeline(email_body[:512])[0]
    sentiment = sentiment_result['label']
    body_lower = email_body.lower()
    is_urgent = any(keyword in body_lower for keyword in urgent_keywords)
    priority = 'Urgent' if is_urgent else 'Not urgent'
    return sentiment, priority

def extract_contact_info(email_text):
    phones = phone_regex.findall(email_text)
    emails = email_regex.findall(email_text)
    return {'phones': phones, 'alt_emails': emails}

def generate_response(email_body, sentiment, priority, context_knowledge=""):
    prompt = f"""
    You are a customer support assistant.
    The following is a customer email:
    \"\"\"{email_body}\"\"\"
    
    Context knowledge:
    \"\"\"{context_knowledge}\"\"\"
    
    Sentiment detected: {sentiment}
    Priority level: {priority}
    
    Generate a professional, friendly, and context-aware response.
    If the customer is frustrated or negative, acknowledge their feelings empathetically.
    Reference any relevant product or service mentioned.
    Response:
    """
    response = openai.Completion.create(
        model="gpt-4",
        prompt=prompt,
        max_tokens=250,
        temperature=0.7,
        top_p=1
    )
    return response.choices[0].text.strip()
'''
(backend_app / 'nlp_service.py').write_text(nlp_service_code.strip())

# Update main.py with full endpoints example
main_py = '''
from fastapi import FastAPI
from app.email_service import fetch_support_emails
from app.nlp_service import analyze_email_priority_and_sentiment, extract_contact_info, generate_response
from app.database import database, engine
from app.models import Base, SupportEmail
from sqlalchemy.orm import Session
from fastapi import Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import sessionmaker

app = FastAPI()

# CORS for frontend interaction
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create DB tables
Base.metadata.create_all(bind=engine)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.on_event("startup")
async def startup():
    await database.connect()

@app.on_event("shutdown")
async def shutdown():
    await database.disconnect()

@app.get("/api/emails")
async def get_emails(db: Session = Depends(get_db)):
    raw_emails = fetch_support_emails()

    emails_list = []
    for mail in raw_emails:
        sentiment, priority = analyze_email_priority_and_sentiment(mail['body'])
        contact_info = extract_contact_info(mail['body'])
        ai_response = generate_response(mail['body'], sentiment, priority)

        # Save or update in DB
        email_record = db.query(SupportEmail).filter(SupportEmail.sender == mail['sender'], SupportEmail.subject == mail['subject']).first()
        if not email_record:
            email_record = SupportEmail(
                sender=mail['sender'],
                subject=mail['subject'],
                body=mail['body'],
                received_at=mail['date'],
                sentiment=sentiment,
                priority=priority,
                contact_info=contact_info,
                ai_response=ai_response,
                status='pending'
            )
            db.add(email_record)
            db.commit()
            db.refresh(email_record)

        emails_list.append({
            'id': email_record.id,
            'sender': email_record.sender,
            'subject': email_record.subject,
            'body': email_record.body,
            'date': email_record.received_at,
            'sentiment': email_record.sentiment,
            'priority': email_record.priority,
            'contact_info': email_record.contact_info,
            'aiResponse': email_record.ai_response,
            'status': email_record.status
        })

    # Sort by priority and date
    emails_sorted = sorted(emails_list, key=lambda x: (x['priority'] != 'Urgent', x['date']), reverse=True)
    return emails_sorted
'''
(backend_app / 'main.py').write_text(main_py.strip())

"Backend with PostgreSQL, Gmail API, NLP, and response generation code created."