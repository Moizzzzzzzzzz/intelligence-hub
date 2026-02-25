# Intelligence Hub

Autonomous Business Analytics Agent powered by Groq LLM and LangGraph.

## Features

- **Multi-format Support**: CSV, PDF, Excel, JSON
- **AI Analysis**: Groq LLM-powered insights and trend detection
- **Auto-visualization**: Matplotlib charts generated automatically
- **PDF Reports**: Professional reports with charts and analysis
- **Persistent History**: SQLite database tracks all analyses
- **Scheduled Reports**: Weekly automated analysis (APScheduler)
- **FastAPI Interface**: RESTful API with auto-generated docs

## Quick Start

### 1. Setup Environment

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Mac/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt