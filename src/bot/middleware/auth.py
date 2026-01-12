from src.config import KHATIB_USER_IDS


def is_khatib(user_id: int) -> bool:
    """Check if the user is an authorized khatib."""
    return user_id in KHATIB_USER_IDS
