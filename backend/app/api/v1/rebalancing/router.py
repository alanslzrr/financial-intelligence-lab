from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.post("/{portfolio_id}")
async def rebalance_portfolio(portfolio_id: int):
    """runs the rebalancing agent on a portfolio and returns recommended actions"""
    # TODO: implement via rebalancing_service
    raise HTTPException(status_code=501, detail="Not implemented yet")
