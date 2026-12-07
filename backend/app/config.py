
import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./aether_x.db"
)

APP_NAME = os.getenv(
    "APP_NAME",
    "AETHER-X API"
)

APP_VERSION = os.getenv(
    "APP_VERSION",
    "0.4.0"
)
