"""qa-boundary-kit: boundary-value test case generation for QA engineers."""

from .core import SpecError, TestCase, generate_cases, render, validate_spec

__all__ = ["SpecError", "TestCase", "generate_cases", "render", "validate_spec"]
__version__ = "0.2.0"
