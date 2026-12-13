READING_PLANNED = "읽을 예정"
READING_IN_PROGRESS = "읽는 중"
READING_DONE = "완독"


def compute_reading_status(pages_read: int, total_pages: int) -> str:
    """읽은 페이지 수와 전체 페이지 수로 독서 상태를 계산한다(저장하지 않음)."""
    if pages_read <= 0:
        return READING_PLANNED
    if pages_read >= total_pages:
        return READING_DONE
    return READING_IN_PROGRESS
