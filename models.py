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