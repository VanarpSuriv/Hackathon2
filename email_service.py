import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
import os

class EmailService:
    def __init__(self):
        # Using environment variables for security
        self.smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        self.smtp_port = int(os.getenv('SMTP_PORT', '587'))
        self.sender_email = os.getenv('SENDER_EMAIL', 'pilotpranav2007@gmail,com')
        self.sender_password = os.getenv('SENDER_PASSWORD', 'fgsg isey plkl zfky ')
        self.enabled = bool(self.sender_email and self.sender_password)
        
        if not self.enabled:
            print("[WARNING] Email service disabled. Set SMTP credentials in .env file")
    
    def send_bunking_alert(self, faculty_name, faculty_email, student_name, reg_number, location, duration_minutes):
        """Send email alert to faculty advisor about student bunking"""
        if not self.enabled:
            print(f"[INFO] Email disabled. Would send to: {faculty_email}")
            return False
        
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f'⚠️ Student Bunking Alert - {student_name}'
            msg['From'] = self.sender_email
            msg['To'] = faculty_email
            
            # HTML email body
            html = f"""
            <html>
              <body style="font-family: Arial, sans-serif; background-color: #f4f4f4; padding: 20px;">
                <div style="max-width: 600px; margin: 0 auto; background-color: white; padding: 30px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1);">
                  <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 20px; border-radius: 8px; margin-bottom: 20px;">
                    <h1 style="color: white; margin: 0; font-size: 24px;">🚨 Bunking Alert</h1>
                  </div>
                  
                  <p style="font-size: 16px; color: #333;">Dear {faculty_name},</p>
                  
                  <p style="font-size: 14px; color: #666;">
                    This is an automated alert from the <strong>EcoTrack Face Recognition System</strong>.
                    A student under your supervision has been detected bunking class.
                  </p>
                  
                  <div style="background-color: #fff3cd; border-left: 4px solid #ffc107; padding: 15px; margin: 20px 0;">
                    <h3 style="margin-top: 0; color: #856404;">Student Details</h3>
                    <table style="width: 100%; font-size: 14px;">
                      <tr>
                        <td style="padding: 5px 0; color: #666;"><strong>Name:</strong></td>
                        <td style="padding: 5px 0; color: #333;">{student_name}</td>
                      </tr>
                      <tr>
                        <td style="padding: 5px 0; color: #666;"><strong>Registration #:</strong></td>
                        <td style="padding: 5px 0; color: #333;">{reg_number}</td>
                      </tr>
                      <tr>
                        <td style="padding: 5px 0; color: #666;"><strong>Location:</strong></td>
                        <td style="padding: 5px 0; color: #333;">{location}</td>
                      </tr>
                      <tr>
                        <td style="padding: 5px 0; color: #666;"><strong>Time Detected:</strong></td>
                        <td style="padding: 5px 0; color: #333;">{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</td>
                      </tr>
                      <tr>
                        <td style="padding: 5px 0; color: #666;"><strong>Duration:</strong></td>
                        <td style="padding: 5px 0; color: #d32f2f; font-weight: bold;">{duration_minutes:.1f} minutes</td>
                      </tr>
                    </table>
                  </div>
                  
                  <p style="font-size: 14px; color: #666;">
                    <strong>Action Required:</strong> Please follow up with the student to understand the reason for absence.
                  </p>
                  
                  <div style="margin-top: 30px; padding-top: 20px; border-top: 1px solid #ddd; font-size: 12px; color: #999;">
                    <p>This is an automated message from EcoTrack System. Please do not reply to this email.</p>
                    <p style="margin: 0;">SVCE - Smart Campus Attendance Management</p>
                  </div>
                </div>
              </body>
            </html>
            """
            
            part = MIMEText(html, 'html')
            msg.attach(part)
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            print(f"[SUCCESS] Email sent to {faculty_email}")
            return True
            
        except Exception as e:
            print(f"[ERROR] Failed to send email: {e}")
            return False
