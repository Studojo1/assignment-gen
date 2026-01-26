# Production Dockerfile for Assignment Copilot Service
# Supports all dependencies including Playwright, PDF processing, image processing, ML libraries, etc.

# Builder stage - install dependencies
# Using Python 3.13 to match pyproject.toml requirement (>=3.13)
# If 3.13 is not available, change to python:3.12-slim and update pyproject.toml
FROM python:3.13-slim AS builder

WORKDIR /app

# Install system dependencies for building Python packages
# This includes everything needed for scientific computing, image processing, PDF, Playwright, etc.
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Build essentials
    gcc \
    g++ \
    make \
    cmake \
    # Python development
    python3-dev \
    # SSL/TLS
    libssl-dev \
    libffi-dev \
    # Image processing (Pillow, matplotlib)
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libfreetype6-dev \
    liblcms2-dev \
    libwebp-dev \
    zlib1g-dev \
    # PDF processing (pdfplumber dependencies)
    libpoppler-cpp-dev \
    pkg-config \
    # Playwright system dependencies
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libpango-1.0-0 \
    libcairo2 \
    libatspi2.0-0 \
    # Fonts for matplotlib and document generation
    fonts-dejavu-core \
    fonts-liberation \
    # Other utilities
    curl \
    wget \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY pyproject.toml ./

# Upgrade pip and install build tools
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# Install Python dependencies
# Install all dependencies from pyproject.toml
RUN pip install --no-cache-dir \
    "anthropic>=0.73.0" \
    "beautifulsoup4>=4.14.2" \
    "boto3>=1.34.0" \
    "ddgs>=9.9.1" \
    "fastapi>=0.115.0" \
    "langchain>=1.0.7" \
    "langchain-classic>=0.1.0" \
    "langchain-community>=0.4.1" \
    "langchain-openai>=1.0.3" \
    "langgraph>=1.0.3" \
    "langserve>=0.3.3" \
    "matplotlib>=3.8.0" \
    "math2docx>=0.1.0" \
    "numpy>=1.26.0" \
    "openai>=2.8.0" \
    "playwright>=1.56.0" \
    "pydantic>=2.12.4" \
    "python-docx>=1.2.0" \
    "python-dotenv>=1.2.1" \
    "python-multipart>=0.0.12" \
    "PyPDF2>=3.0.0" \
    "pdfplumber>=0.11.0" \
    "Pillow>=10.0.0" \
    "requests>=2.32.0" \
    "uvicorn[standard]>=0.32.0" \
    "mangum>=0.18.0" \
    "motor>=3.3.0" \
    "pymongo>=4.6.0" \
    "python-dateutil>=2.8.0" \
    "pyjwt>=2.10.1" \
    "openpyxl>=3.1.0" \
    "scipy>=1.11.0" \
    "scikit-learn>=1.3.0" \
    "pandas>=2.0.0" \
    "reportlab>=4.0.0" \
    "nest-asyncio>=1.5.8" \
    "qdrant-client>=1.7.0" \
    "prometheus-client>=0.21.0"

# Install Playwright browsers and dependencies
RUN playwright install chromium && \
    playwright install-deps chromium

# Runtime stage - minimal image with only runtime dependencies
FROM python:3.13-slim

WORKDIR /app

# Install runtime system dependencies (no build tools)
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Image processing runtime
    libjpeg62-turbo \
    libpng16-16 \
    libtiff6 \
    libfreetype6 \
    liblcms2-2 \
    libwebp7 \
    zlib1g \
    # PDF processing runtime
    poppler-utils \
    # Playwright runtime dependencies
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    libpango-1.0-0 \
    libcairo2 \
    libatspi2.0-0 \
    libx11-6 \
    libxext6 \
    libxrender1 \
    libxtst6 \
    # Fonts for matplotlib and document generation
    fonts-dejavu-core \
    fonts-liberation \
    # Health check
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copy Python dependencies from builder
COPY --from=builder /usr/local/lib/python3.13/site-packages /usr/local/lib/python3.13/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy Playwright browsers from builder
COPY --from=builder /root/.cache/ms-playwright /home/appuser/.cache/ms-playwright

# Copy application code
COPY src/ ./src/
COPY worker_generate.py ./
COPY pyproject.toml ./

# Set PYTHONPATH to include src and current directory
ENV PYTHONPATH="/app/src:/app"

# Set Playwright environment variables
ENV PLAYWRIGHT_BROWSERS_PATH=/home/appuser/.cache/ms-playwright
ENV PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS=true

# Set matplotlib backend (non-interactive for container)
ENV MPLBACKEND=Agg

# Change ownership of app directory and playwright cache
RUN chown -R appuser:appuser /app /home/appuser/.cache

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Health check (if we add HTTP server later)
# HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
#     CMD curl -f http://localhost:8000/api/health || exit 1

# Default: keep container running (worker calls Python script directly)
CMD ["tail", "-f", "/dev/null"]
