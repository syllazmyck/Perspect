import os


def get_database_url() -> str:
    return os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://perspect:perspect@localhost:5433/perspect",
    )


def get_tick_buffer_size() -> int:
    raw_value = os.getenv("TICK_BUFFER_SIZE", "2000")
    try:
        return max(100, int(raw_value))
    except ValueError:
        return 2000
