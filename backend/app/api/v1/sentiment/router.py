from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/{symbol}")
async def get_sentiment(symbol: str):
    """gets the sentiment score for a stock symbol based on recent news"""
    # TODO: implement via sentiment_service
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.get("/portfolio/{portfolio_id}")
async def get_portfolio_sentiment(portfolio_id: int):
    """gets aggregated sentiment for all assets in a portfolio"""
    # TODO: implement via sentiment_service
    raise HTTPException(status_code=501, detail="Not implemented yet")
