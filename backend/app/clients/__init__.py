"""
clients for external services.

this package holds the clients we use to talk to external apis:
- alpha_vantage: financial market data
- openai: ai-powered analysis
"""

from app.clients.alpha_vantage_client import AlphaVantageClient
from app.clients.openai_client import OpenAIClient

__all__ = ["AlphaVantageClient", "OpenAIClient"]
