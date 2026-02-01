# 🚀 QUICK START GUIDE - ECOTRACK

## ✅ System is Ready to Use!

Your face recognition system is now running!

---

## 🔗 Access Links

### **Web Interface:**
Open in your browser: `index.html`  
(Should have opened automatically)

### **Backend API:**
http://localhost:5001

### **Video Feed:**
http://localhost:5001/video_feed

---

## 📝 Quick Steps to Get Started

### 1. Add a Faculty Advisor First
1. Open the web interface
2. Click "Student Management" tab
3. Click "Add Faculty Advisor"
4. Enter:
   - Name: `Dr. John Smith`
   - Email: `john.smith@svce.ac.in`
5. Click "Add Faculty"

### 2. Add Students
1. Click "Add Student"
2. Enter student details:
   - Name: (must match trained face name)
   - Registration Number: e.g., `2025IT1001`
   - Select Faculty Advisor
3. Click "Add Student"

### 3. Test Face Recognition
1. Go to "Live Monitor" tab
2. Position your face in front of the camera
3. If your face is trained in the system, you'll see:
   - Bounding box around your face
   - Your name displayed
   - Status (Bunking/Authorized/In Class)

### 4. Test Email Notifications
If a student without exemption is detected:
- An alert appears in the right sidebar
-  An email is sent to their faculty advisor (if email is configured)

---

## 🎨 Features You Can Use

### Live Monitor
- Real-time face detection and recognition
- Color-coded status indicators
- Live alert feed
- Detection overlays with names

### Student Management
- Add/edit/delete students
- Assign faculty advisors
- View all student records
- Search functionality

### Email Alerts
- Automatic email to faculty advisors
- Professional HTML email template
- Includes student details and bunking duration

---

## ⚙️ Optional: Configure Email Notifications

To enable email alerts:

1. Create a `.env` file in the main folder
2. Add these lines:
```
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SENDER_EMAIL=your-email@gmail.com
SENDER_PASSWORD=your-app-password
```

3. For Gmail App Password:
   - Go to https://myaccount.google.com/security
   - Enable 2-Step Verification
   - Generate App Password under "App passwords"
   - Use this password in `.env`

4. Restart the backend server

---

## 🛑 How to Stop the System

1. Close the web browser
2. In the terminal running `python server.py`, press `Ctrl+C`

---

## 🔄 How to Restart

**Option 1:** Double-click `START_ECOTRACK.bat`

**Option 2:** Manual:
```bash
python server.py
# Then open index.html in browser
```

---

## 🐛 Common Issues

### Camera not showing?
- Close other apps using the camera (Zoom, Teams, etc.)
- Restart the server

### Backend not connecting?
- Check if server is running: Look for "server starting on http://localhost:5001"
- Verify no other app is using port 5001

### Face not recognized?
- Ensure the student name in database matches the trained name exactly
- Check lighting conditions

---

## 📧 Test Email Example

When a student is detected bunking, the faculty advisor receives:

```
Subject: ⚠️ Student Bunking Alert - John Doe

Dear Dr. Smith,

This is an automated alert from the EcoTrack Face Recognition System.
A student under your supervision has been detected bunking class.

Student Details:
- Name: John Doe
- Registration #: 2025IT1001
- Location: Main Corridor
- Time Detected: 2026-02-01 21:25:30
- Duration: 15.7 minutes

Action Required: Please follow up with the student.
```

---

## 🎯 Next Steps

1. ✅ Add faculty advisors
2. ✅ Add students and link to advisors
3. ✅ Test face recognition
4. ✅ (Optional) Configure email
5. ✅ Monitor real-time detections

---

## 📱 Directory Structure

```
├── server.py              ← Backend server
├── database.py            ← Database operations
├── email_service.py       ← Email sending
├── index.html             ← Web interface
├── ecotrack.db            ← Student data (auto-created)
├── .env                   ← Email config (you create)
└── START_ECOTRACK.bat     ← Quick launcher
```

---

## 🌟 Enjoy using EcoTrack!

For detailed documentation, see `README_ECOTRACK.md`
