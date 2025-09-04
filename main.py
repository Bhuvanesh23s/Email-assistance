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