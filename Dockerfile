FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create directories for SQLite database and static files
RUN mkdir -p /app/data /app/src/web/static

# Expose port for web dashboard (optional)
EXPOSE 8080

# Run the bot by default
CMD ["python", "run.py"]
