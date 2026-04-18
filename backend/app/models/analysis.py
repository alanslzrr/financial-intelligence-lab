"""
orm models for ai analysis

we define:
- AnalysisType: enum for analysis type (PORTFOLIO, ASSET)
- AnalysisStatus: enum for analysis state
- Analysis: result of an ai generated analysis
- AnalysisRequest: log of analysis requests

the cache system lets us:
1. avoid generating the same analysis repeatedly (saves api costs)
2. respond quickly to repeated requests
3. track ai usage for metrics
"""
import uuid
import enum
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import Column, String, DateTime, ForeignKey, Enum as SQLEnum, Text, JSON, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.core.database import Base


class AnalysisType(str, enum.Enum):
    """
    type of analysis requested

    PORTFOLIO: analysis of a full portfolio (all positions)
    ASSET: analysis of a specific asset
    """
    PORTFOLIO = "PORTFOLIO"
    ASSET = "ASSET"


class AnalysisStatus(str, enum.Enum):
    """
    state of the analysis process

    PENDING: requested but not yet processed
    COMPLETED: analysis completed successfully
    FAILED: error while generating the analysis
    """
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Analysis(Base):
    """
    ai generated analysis stored in cache

    we save the result of an analysis so we can serve it multiple times
    without calling openai again (which is expensive in money and time)

    the cache expires after some time (eg 24 hours) because
    market conditions change constantly

    fields:
        id: analysis uuid
        analysis_type: PORTFOLIO or ASSET
        user_id: owner that requested/generated the cached analysis
        portfolio_id: if it is a portfolio analysis (nullable)
        asset_symbol: if it is an asset analysis (nullable)
        analysis_text: ai generated text
        technical_indicators: json with calculated indicators
        generated_at: when it was generated
        expires_at: when the cache expires
    """
    __tablename__ = "analyses"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # analysis type
    analysis_type = Column(SQLEnum(AnalysisType), nullable=False, index=True)

    # owner of the cached analysis. this prevents cross-user history leaks.
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    
    # references (only one should be present depending on the type)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=True, index=True)
    asset_symbol = Column(String(20), nullable=True, index=True)
    
    # analysis content
    # the text can be long (several paragraphs of explanation)
    analysis_text = Column(Text, nullable=False)
    
    # calculated technical indicators (rsi, sma, volatility, etc)
    # we store them as json for flexibility
    technical_indicators = Column(JSON, default=dict, nullable=False)
    
    # cache control
    generated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False)  # calculated on creation
    
    # timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # relationship with Portfolio (if applicable)
    user = relationship("User")
    portfolio = relationship("Portfolio")
    
    def is_expired(self) -> bool:
        """
        we check if the analysis has expired

        an expired analysis should be regenerated to reflect
        current market conditions

        returns:
            bool: true if expired, false if still valid
        """
        return datetime.utcnow() > self.expires_at
    
    @staticmethod
    def get_disclaimer() -> str:
        """
        we return the standard legal disclaimer for financial analyses

        we always include this disclaimer to make it clear the analysis
        is informational and not financial advice

        returns:
            str: disclaimer text
        """
        return (
            "DISCLAIMER: Este analisis es generado por inteligencia artificial "
            "con fines informativos unicamente. No constituye asesoria financiera, "
            "de inversion o recomendacion de compra/venta. Las inversiones implican "
            "riesgos y el rendimiento pasado no garantiza resultados futuros. "
            "Consulte con un asesor financiero certificado antes de tomar decisiones "
            "de inversion."
        )
    
    def __repr__(self) -> str:
        return f"<Analysis(type={self.analysis_type}, generated_at='{self.generated_at}')>"


class AnalysisRequest(Base):
    """
    log of analysis requests

    useful for:
    - audit: who requested what and when
    - metrics: ai system usage
    - debugging: tracing errors in generation
    - billing: tracking api costs

    fields:
        id: request uuid
        user_id: user who requested it
        analysis_type: requested type
        portfolio_id: analyzed portfolio (if applicable)
        asset_symbol: analyzed asset (if applicable)
        status: PENDING, COMPLETED or FAILED
        error_message: if it failed, what error occurred
        analysis_id: reference to the generated analysis (if completed)
    """
    __tablename__ = "analysis_requests"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # user who made the request
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # what was requested
    analysis_type = Column(SQLEnum(AnalysisType), nullable=False)
    portfolio_id = Column(UUID(as_uuid=True), ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=True)
    asset_symbol = Column(String(20), nullable=True)
    
    # request status
    status = Column(SQLEnum(AnalysisStatus), default=AnalysisStatus.PENDING, nullable=False, index=True)
    
    # if it failed, the error message
    error_message = Column(Text, nullable=True)
    
    # if completed, reference to the generated analysis
    analysis_id = Column(UUID(as_uuid=True), ForeignKey("analyses.id", ondelete="SET NULL"), nullable=True)
    
    # timestamps
    requested_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    
    # relationships
    user = relationship("User")
    portfolio = relationship("Portfolio")
    analysis = relationship("Analysis")
    
    def __repr__(self) -> str:
        return f"<AnalysisRequest(type={self.analysis_type}, status={self.status})>"
