# Use a lightweight Python image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Create and set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the project
COPY . .

# Cloud Run expects the container to listen on PORT=8080
ENV PORT=8080

# Expose port 8080
EXPOSE 8080

# Start the Flask app
CMD ["python", "app.py"]
