"""ExpoGen AI & Decision Engine (standalone package)."""
from .decision_engine import evaluate
from .mock_validator import InMemoryValidator, MockValidator
from .schemas import Case, DecisionResult, ENGINE_VERSION

__version__ = ENGINE_VERSION
__all__ = ["evaluate", "Case", "DecisionResult", "MockValidator", "InMemoryValidator"]
