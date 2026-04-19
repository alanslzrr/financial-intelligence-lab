"""llm decision orchestration services.

four blocks on top of the rebalancing output: bias gate, timing,
devil's advocate, final report. reglas deterministas primero, el LLM solo
enriquece y sintetiza.

the orchestrator is intentionally NOT re-exported here: it depends on the
rebalancing agent (and therefore ortools). importing a pure service like
BiasGateService should not require the heavy optimization stack. pull the
orchestrator from the submodule when you need it:

    from app.services.llm.decision_orchestrator import DecisionOrchestrator
"""
