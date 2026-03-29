from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.post("/{symbol}")
async def predict_price(symbol: str):
    """predicts future prices for a symbol using the ml model"""
    # TODO: implement via prediction_service
    raise HTTPException(status_code=501, detail="Not implemented yet")


@router.post("/optimization/{portfolio_id}")
async def optimize_portfolio(portfolio_id: int):
    """computes optimal asset weights for a portfolio"""
    # TODO: implement via optimization_service
    raise HTTPException(status_code=501, detail="Not implemented yet")
