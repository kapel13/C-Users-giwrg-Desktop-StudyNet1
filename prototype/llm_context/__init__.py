"""LLM-assisted statement context extraction layer.

This module will eventually take a natural-language physics problem statement
and return structured metadata (scenario, givens, goal, etc.) for the
deterministic path discovery engine.

Current status: deterministic stub extractor with rule-based keyword matching.
No live LLM API calls are made yet.
"""
