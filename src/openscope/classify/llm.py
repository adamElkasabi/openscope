"""Compatibility aliases for the concrete provider adapter; no duplicate request policy."""

from openscope.infrastructure.ai.anthropic import CATEGORY_GUIDE as CATEGORY_GUIDE
from openscope.infrastructure.ai.anthropic import DEFAULT_MODEL as DEFAULT_MODEL
from openscope.infrastructure.ai.anthropic import FALLBACK_BETA as FALLBACK_BETA
from openscope.infrastructure.ai.anthropic import MAX_ENUM as MAX_ENUM
from openscope.infrastructure.ai.anthropic import SYSTEM_TEMPLATE as SYSTEM_TEMPLATE
from openscope.infrastructure.ai.anthropic import LLMClassifier as LLMClassifier
from openscope.infrastructure.ai.anthropic import MessagesClient as MessagesClient
from openscope.infrastructure.ai.anthropic import Usage as Usage
from openscope.infrastructure.ai.anthropic import _catalogue as _catalogue
from openscope.infrastructure.ai.anthropic import _schema as _schema

__all__ = [
    "DEFAULT_MODEL",
    "FALLBACK_BETA",
    "CATEGORY_GUIDE",
    "SYSTEM_TEMPLATE",
    "MAX_ENUM",
    "MessagesClient",
    "Usage",
    "LLMClassifier",
]
