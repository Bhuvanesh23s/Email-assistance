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