# Use a lightweight Python image
FROM python:3.9-slim

WORKDIR /app

# Install system dependencies for OpenCV and Face Recognition
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    build-essential \
    cmake \
    libopenblas-dev \
    liblapack-dev \
    libx11-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all code (including index.html and models)
COPY . .

# Expose port (Render/Heroku will override this via environment variable)
EXPOSE 5001

# Run with Gunicorn and Eventlet for high-speed Socket.IO
CMD ["gunicorn", "--worker-class", "eventlet", "-w", "1", "--threads", "10", "--bind", "0.0.0.0:5001", "server:app"]
