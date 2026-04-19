"""opportunity scout service package.

this package holds the four pieces that turn a universe + a risk profile
into a ranked shortlist:

    - universe.py: resolve the ticker list from the user's choice.
    - features.py: build a per-ticker snapshot (prices, indicators,
      sentiment, prediction, fundamentals, news, freshness).
    - scoring.py: apply deterministic scoring and risk-profile weights,
      rank the universe and pick the shortlist.
    - reviewer.py: ask the llm for reasoning on the shortlist and answer
      follow-up questions against the frozen snapshot.

the orchestrator (opportunity_service.py, one level up) stitches these
together, writes the run to the database and returns the response.
"""
