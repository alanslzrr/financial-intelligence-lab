from uuid import UUID

from app.core.celery_app import celery_app
from app.schemas.rebalancing import RebalancingRequest
from app.services.rebalancing_service import RebalancingService
from app.tasks.utils import complete_tracked_session, fail_tracked_session, open_tracked_session


@celery_app.task(name="app.tasks.rebalancing.generate_recommendation", bind=True)
def generate_recommendation(
    self,
    portfolio_id: str,
    signals: dict | None = None,
    user_id: str | None = None,
):
    """
    async task: generate a rebalancing recommendation.
    we run this on the 'default' queue.

    args:
        portfolio_id: uuid of the portfolio
        signals: input signals (sentiment, predictions, etc)

    returns:
        dict with the rebalancing recommendation
    """
    db, tracker = open_tracked_session(
        task_id=self.request.id,
        task_type="rebalancing",
        input_params={"portfolio_id": portfolio_id, "signals": signals or {}},
        user_id=user_id,
    )
    try:
        service = RebalancingService(db)
        response = service.rebalance(
            portfolio_id=UUID(portfolio_id),
            request=RebalancingRequest(
                risk_tolerance=0.5,
                constraints=[],
                use_sentiment=True,
                use_predictions=True,
            ),
        )
        payload = response.model_dump(mode="json")
        complete_tracked_session(db, tracker, payload)
        return payload
    except Exception as exc:
        fail_tracked_session(db, tracker, exc)
        raise
