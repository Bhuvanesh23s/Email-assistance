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
    """{email_body}"""

    Context knowledge:
    """{context_knowledge}"""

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