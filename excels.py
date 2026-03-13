import pandas as pd
from datetime import datetime, timedelta
from database import get_db
from email_service import EmailService
import os

def generate_attendance_excel(report_type='daily', date_filter=None):
    """Generate attendance Excel report"""
    
    db = get_db()
    
    if report_type == 'daily':
        if not date_filter:
            date_filter = datetime.now().strftime('%Y-%m-%d')
        
        query = """
            SELECT 
                s.registration_number,
                s.name,
                c.name as class_name,
                c.start_time,
                c.end_time,
                a.status,
                a.timestamp
            FROM attendance a
            JOIN students s ON a.student_id = s.id
            JOIN classes c ON a.class_id = c.id
            WHERE DATE(a.timestamp) = ?
            ORDER BY a.timestamp DESC
        """
        data = db.execute(query, (date_filter,)).fetchall()
        filename = f"attendance_{date_filter.replace('-', '')}.xlsx"
        
    elif report_type == 'weekly':
        end_date = datetime.now()
        start_date = end_date - timedelta(days=7)
        
        query = """
            SELECT 
                s.registration_number,
                s.name,
                COUNT(CASE WHEN a.status = 'Present' THEN 1 END) as present_count,
                COUNT(CASE WHEN a.status = 'Bunking' THEN 1 END) as bunking_count,
                COUNT(*) as total_classes
            FROM students s
            LEFT JOIN attendance a ON s.id = a.student_id
            WHERE DATE(a.timestamp) BETWEEN ? AND ?
            GROUP BY s.id
            ORDER BY s.name
        """
        data = db.execute(query, (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'))).fetchall()
        filename = f"weekly_summary_{end_date.strftime('%Y%m%d')}.xlsx"
        
    elif report_type == 'monthly':
        if not date_filter:
            date_filter = datetime.now().strftime('%Y-%m')
        
        query = """
            SELECT 
                s.registration_number,
                s.name,
                COUNT(CASE WHEN a.status = 'Present' THEN 1 END) as present_count,
                COUNT(CASE WHEN a.status = 'Bunking' THEN 1 END) as bunking_count,
                COUNT(*) as total_classes,
                ROUND(COUNT(CASE WHEN a.status = 'Present' THEN 1 END) * 100.0 / COUNT(*), 2) as attendance_percentage
            FROM students s
            LEFT JOIN attendance a ON s.id = a.student_id
            WHERE strftime('%Y-%m', a.timestamp) = ?
            GROUP BY s.id
            ORDER BY attendance_percentage DESC
        """
        data = db.execute(query, (date_filter,)).fetchall()
        filename = f"monthly_{date_filter.replace('-', '')}.xlsx"
        
    elif report_type == 'bunking':
        if not date_filter:
            date_filter = datetime.now().strftime('%Y-%m')
        
        query = """
            SELECT 
                s.registration_number,
                s.name,
                c.name as class_name,
                c.start_time,
                a.timestamp
            FROM attendance a
            JOIN students s ON a.student_id = s.id
            JOIN classes c ON a.class_id = c.id
            WHERE a.status = 'Bunking' AND strftime('%Y-%m', a.timestamp) = ?
            ORDER BY a.timestamp DESC
        """
        data = db.execute(query, (date_filter,)).fetchall()
        filename = f"bunking_report_{date_filter.replace('-', '')}.xlsx"
    
    # Convert to DataFrame
    columns = [description[0] for description in db.execute(query, (date_filter,) if date_filter else ()).description]
    df = pd.DataFrame(data, columns=columns)
    
    # Create output directory if not exists
    os.makedirs('reports', exist_ok=True)
    filepath = os.path.join('reports', filename)
    
    # Write to Excel with formatting
    with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Report')
        
        # Auto-adjust column widths
        worksheet = writer.sheets['Report']
        for idx, col in enumerate(df.columns):
            max_length = max(df[col].astype(str).apply(len).max(), len(col)) + 2
            worksheet.column_dimensions[chr(65 + idx)].width = max_length
    
    return filepath

def send_report_email(filepath, recipient_email):
    """Send report via email"""
    email_service = EmailService()
    
    if not email_service.enabled:
        print("[WARN] Email service not configured")
        return False
    
    subject = f"Attendance Report - {datetime.now().strftime('%Y-%m-%d')}"
    body = f"""
    <html>
    <body>
        <h2>Attendance Report</h2>
        <p>Please find attached the attendance report generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}.</p>
        <p>This is an automated email from the EcoTrack Attendance System.</p>
    </body>
    </html>
    """
    
    try:
        # You'll need to add attachment support to email_service.py
        print(f"[INFO] Sending report to {recipient_email}")
        # email_service.send_email(recipient_email, subject, body, attachment=filepath)
        return True
    except Exception as e:
        print(f"[ERROR] Failed to send email: {e}")
        return False

if __name__ == "__main__":
    # Test generation
    print("Generating daily report...")
    filepath = generate_attendance_excel('daily')
    print(f"Report generated: {filepath}")
