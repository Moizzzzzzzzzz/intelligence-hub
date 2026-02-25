import sys
import os

if __name__ == "__main__":
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import logging
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from typing import List, Optional, Dict

from app.config import settings

logger = logging.getLogger(__name__)


class EmailSender:
    """
    SMTP email sender for report delivery.
    Configure via .env: SMTP_SERVER, SMTP_PORT, SENDER_EMAIL, SENDER_PASSWORD
    """
    
    def __init__(self):
        self.smtp_server = getattr(settings, 'SMTP_SERVER', 'smtp.gmail.com')
        self.smtp_port = getattr(settings, 'SMTP_PORT', 587)
        self.sender_email = getattr(settings, 'SENDER_EMAIL', None)
        self.sender_password = getattr(settings, 'SENDER_PASSWORD', None)
    
    def send_report(self, recipient: str, subject: str, body: str, 
                    attachment_path: Path, attachment_name: Optional[str] = None) -> bool:
        """
        Send email with PDF attachment.
        """
        if not self.sender_email or not self.sender_password:
            logger.warning("Email credentials not configured")
            return False
        
        try:
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = recipient
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'html'))
            
            if attachment_path.exists():
                with open(attachment_path, "rb") as f:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(f.read())
                
                encoders.encode_base64(part)
                filename = attachment_name or attachment_path.name
                part.add_header(
                    "Content-Disposition",
                    f"attachment; filename= {filename}",
                )
                msg.attach(part)
            
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            logger.info(f"Email sent to {recipient}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False
    
    def send_bulk(self, recipients: List[str], subject: str, body: str, 
                  attachment_path: Path) -> Dict[str, bool]:
        """Send to multiple recipients."""
        results = {}
        for recipient in recipients:
            results[recipient] = self.send_report(recipient, subject, body, attachment_path)
        return results


if __name__ == "__main__":
    print("✅ EmailSender module loaded")
    print("   Configure SMTP in .env to enable email delivery")
    print("   Required: SMTP_SERVER, SMTP_PORT, SENDER_EMAIL, SENDER_PASSWORD")