"""
Configuration module for GAIA Agent
Handles environment variables and cross-platform settings
"""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# API Keys
DASHSCOPE_API_KEY = os.getenv("DASHSCOPE_API_KEY")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

# Project paths (cross-platform)
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"
CACHE_DIR = PROJECT_ROOT / "cache"
LOGS_DIR = PROJECT_ROOT / "logs"

# Create directories if they don't exist
CACHE_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# Model configuration
QWEN_MODEL = "qwen-max"  # Using Qwen-Max for best performance
QWEN_TEMPERATURE = 0.1  # Low temperature for more deterministic outputs

# Agent configuration
MAX_ITERATIONS = 30  # Maximum reasoning iterations
TIMEOUT_SECONDS = 1800  # 30 minutes timeout per question

# Browser configuration (cross-platform)
BROWSER_HEADLESS = True  # Always headless for Linux compatibility
BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
]

# Tool configuration
ENABLE_CODE_EXECUTION = True
ENABLE_WEB_SEARCH = True
ENABLE_BROWSER_AUTOMATION = True
ENABLE_FILE_PARSING = True

# Validation
if not DASHSCOPE_API_KEY:
    raise ValueError("DASHSCOPE_API_KEY not found in environment variables")
if not TAVILY_API_KEY:
    raise ValueError("TAVILY_API_KEY not found in environment variables")
