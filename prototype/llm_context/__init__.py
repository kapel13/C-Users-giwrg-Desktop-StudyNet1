"""LLM-assisted statement context extraction layer.

This module takes a natural-language physics problem statement and returns
structured metadata (scenario, givens, goal, etc.) for the deterministic
path discovery engine.

Two extractors are available:
- StubStatementContextExtractor: deterministic keyword-based (for tests)
- OpenAIStatementContextExtractor: real LLM-backed (requires OpenAI API key)

StatementContextExtractor is a backward-compatible alias for the stub.
Code that wants the real provider-backed path should instantiate
OpenAIStatementContextExtractor explicitly.
"""
