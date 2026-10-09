import os

class Settings:
    PROJECT_NAME: str = "Digi Twin - Emergency Infrastructure"
    VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    
    # Defaults to local SQLite, easily switchable to PostgreSQL via env var
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./digitwin.db")
    
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", 8000))
    CORS_ORIGINS: list = ["*"]

settings = Settings()
