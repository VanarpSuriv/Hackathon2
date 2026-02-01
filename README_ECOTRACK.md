# EcoTrack - Face Recognition Attendance & Bunking Detection System

A complete real-time face recognition system with automated email notifications for bunking detection.

## 🚀 Features

- **Real-time Face Detection** - Live video feed with face recognition
- **Bunking Detection** - Automatic detection and alerts for students bunking class
- **Email Notifications** - Automated emails to faculty advisors when students are detected bunking
- **Student Management** - Add, edit, and manage student records
- **Faculty Advisor System** - Link students to faculty advisors for notifications
- **Exemption System** - Authorize students with valid reasons
- **Beautiful UI** - Modern glassmorphic design with smooth animations

## 📋 Prerequisites

- Python 3.7 or higher
- Webcam
- Gmail account (for email notifications - optional)

## 🔧 Installation

### 1. Install Python Dependencies

```bash
pip install flask flask-cors flask-socketio python-dotenv opencv-python imutils joblib scikit-learn numpy
```

### 2. Configure Email (Optional)

Create a `.env` file in the project root:

```env
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SENDER_EMAIL=your-email@gmail.com
SENDER_PASSWORD=your-app-password
```

**Note:** For Gmail, you need to generate an App Password:
1. Go to Google Account Settings
2. Security → 2-Step Verification → App Passwords
3. Generate a new app password for "Mail"
4. Use this password in the `.env` file

If you skip this step, the system will work but email notifications will be disabled.

## 🎯 Usage

### Start the Backend Server

```bash
python server.py
```

The server will start on **http://localhost:5001**

You should see:
```
[INFO] Database initialized successfully
[INFO] loading face detector...
[INFO] loading face recognizer...
[INFO] loading trained model...
[INFO] starting video stream (DSHOW)...

============================================================
[SUCCESS] EcoTrack Backend Server Starting
[INFO] API Server: http://localhost:5001
[INFO] Video Feed: http://localhost:5001/video_feed
[INFO] Email Notifications: Enabled/Disabled
============================================================
```

### Access the Web Interface

Open `index.html` in your web browser:

**Option 1:** Double-click `index.html`

**Option 2:** Open directly:
```
file:///C:/Users/YOUR_USERNAME/Downloads/face-recognition-using-deep-learning-master/face-recognition-using-deep-learning-master/index.html
```

**Option 3:** Use the live link (if backend is running):
```
http://localhost:5001
```

## 📱 Using the System

### 1. Add Faculty Advisors

1. Go to "Student Management" tab
2. Click "Add Faculty Advisor"
3. Enter name and email
4. Click "Add Faculty"

### 2. Add Students

1. Click "Add Student"
2. Enter student details:
   - Full Name (must match the name used in face recognition training)
   - Registration Number
   - Select Faculty Advisor
3. Click "Add Student"

### 3. Monitor Live Feed

1. Go to "Live Monitor" tab
2. The webcam feed will automatically start
3. Detected faces will show bounding boxes with:
   - **Green** = Authorized (student on exemption list)
   - **Red** = Bunking (no exemption)
   - **Blue** = In Class

### 4. Bunking Alerts

When a student is detected bunking:
1. An alert appears in the right sidebar
2. An email is automatically sent to their faculty advisor
3. The email includes:
   - Student name and registration number
   - Location detected
   - Time of detection
   - Total duration of bunking

## 🏗️ Project Structure

```
face-recognition-using-deep-learning-master/
├── server.py                  # Flask backend with API endpoints
├── database.py                # SQLite database layer
├── email_service.py           # Email notification service
├── index.html                 # Web interface (React via CDN)
├── ecotrack.db                # SQLite database (auto-created)
├── .env                       # Email configuration (you create)
├── face_detection_model/      # Face detection model files
├── openface_nn4.small2.v1.t7  # Face embedding model
└── output/
    ├── recognizer.joblib      # Trained face recognizer
    └── le.joblib              # Label encoder
```

## 🔌 API Endpoints

### Students
- `GET /api/students` - List all students
- `POST /api/students` - Add new student
- `PUT /api/students/<id>` - Update student
- `DELETE /api/students/<id>` - Delete student

### Faculty Advisors
- `GET /api/faculty` - List all faculty advisors
- `POST /api/faculty` - Add new faculty advisor

### Exemptions
- `GET /api/exemptions` - List active exemptions
- `POST /api/exemptions` - Add exemption
- `DELETE /api/exemptions/<id>` - Remove exemption

### Bunking Logs
- `GET /api/bunking-logs` - View bunking history

### Real-time
- WebSocket connection for live detection updates
- `/video_feed` - MJPEG video stream

## 🎨 UI Features

- **Glassmorphic Design** - Modern, translucent panels
- **Real-time Updates** - SocketIO for instant detection notifications
- **Responsive Layout** - Works on desktop and tablets
- **Smooth Animations** - Fade-ins, slides, and transitions
- **Status Indicators** - Color-coded detection overlays

## 🐛 Troubleshooting

### Camera Not Working
- Ensure no other application is using the camera
- Check camera permissions in Windows Settings
- Try closing and restarting the server

### Email Not Sending
- Verify `.env` file exists and contains correct credentials
- For Gmail, ensure you're using an App Password (not regular password)
- Check that 2-Step Verification is enabled on your Gmail account

### Backend Not Connecting
- Ensure `python server.py` is running
- Check console for errors
- Verify port 5001 is not being used by another application

### Face Not Recognized
- Ensure the student name in the database exactly matches the trained name
- Check that the face recognition model is properly trained
- Verify lighting conditions are adequate

## 📧 Email Notification Format

Faculty advisors receive beautifully formatted HTML emails with:
- Student details (name, registration number)
- Detection location
- Timestamp
- Total bunking duration
- Professional styling with college branding

## 🔒 Security Notes

- Never commit `.env` file to version control
- Use App Passwords instead of regular Gmail passwords
- The system runs on localhost by default (not exposed to internet)
- Student data is stored in local SQLite database

## 📄 License

This project is for educational purposes.

## 🙋 Support

For issues or questions:
1. Check the troubleshooting section above
2. Ensure all dependencies are installed
3. Verify backend server is running
4. Check browser console for errors (F12)

---

**Version:** 1.0.0  
**Last Updated:** February 2026  
**Developed for:** SVCE Smart Campus Initiative
