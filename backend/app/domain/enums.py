"""도메인 값(열거형). DB의 CHECK 제약과 같은 값 집합을 사용합니다. (코딩 규칙 6.6)"""

from enum import StrEnum


class Role(StrEnum):
    STUDENT = "STUDENT"
    INSTRUCTOR = "INSTRUCTOR"
    ADMIN = "ADMIN"


class Language(StrEnum):
    JAVA = "JAVA"
    C = "C"
    CPP = "CPP"


class SubmissionStatus(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    GRADED = "GRADED"
    ERROR = "ERROR"


class Verdict(StrEnum):
    """테스트 판정: 정답, 오답, 컴파일 오류, 런타임 오류, 시간·메모리·출력 초과."""

    AC = "AC"
    WA = "WA"
    CE = "CE"
    RE = "RE"
    TLE = "TLE"
    MLE = "MLE"
    OLE = "OLE"


class FeedbackStatus(StrEnum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    FALLBACK = "FALLBACK"
    UNAVAILABLE = "UNAVAILABLE"


class ReviewDecision(StrEnum):
    APPROVE = "APPROVE"
    EDIT_APPROVE = "EDIT_APPROVE"
    REJECT = "REJECT"


class ReviewMode(StrEnum):
    """AUTO: 검증을 통과하면 바로 공개, ALL: 모든 피드백을 교수가 검토."""

    AUTO = "AUTO"
    ALL = "ALL"


class ErrorType(StrEnum):
    """평가 세트의 오류 유형 레이블."""

    COMPILE_ERROR = "COMPILE_ERROR"
    WRONG_ANSWER = "WRONG_ANSWER"
    RUNTIME_ERROR = "RUNTIME_ERROR"
    TIME_LIMIT = "TIME_LIMIT"
    MEMORY_LIMIT = "MEMORY_LIMIT"
    OUTPUT_LIMIT = "OUTPUT_LIMIT"
