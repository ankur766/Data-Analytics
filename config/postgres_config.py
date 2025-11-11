import os
from dotenv import load_dotenv

load_dotenv()
POSTGRES_URL=os.getenv("POSTGRES_URL")
POSTGRES_USER=os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD=os.getenv("POSTGRES_PASSWORD")
POSTGRES_DB=os.getenv("POSTGRES_DB")
POSTGRES_HOST=os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT=os.getenv("POSTGRES_PORT", 5432)
POSTGRES_CONFIG = {
    'user': POSTGRES_USER,
    'password': POSTGRES_PASSWORD,
    'database': POSTGRES_DB,
    'host': POSTGRES_HOST,
    'port': POSTGRES_PORT,
    'url': os.getenv("POSTGRES_URL","postgresql://myuser:mypassword@localhost:5432/mydb"),
    'min_pool_size': 2,
    'max_pool_size': 10,
    'command_timeout': 60
}

CACHE_CONFIG = {
    'expiry_hours': int(os.getenv('CACHE_EXPIRY_HOURS', 24)),
    'max_size_mb': int(os.getenv('MAX_CACHE_SIZE_MB', 100))
}

# Export CACHE_EXPIRY_HOURS for backward compatibility
CACHE_EXPIRY_HOURS = CACHE_CONFIG['expiry_hours']