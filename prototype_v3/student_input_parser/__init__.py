"""
student_input_parser — Parse free-text student submissions into typed steps.

STATUS: Largely unchanged from prototype_v2. Import fixes for QuantityRef.
SOURCE: prototype_v2/student_input_parser/

Pipeline:
  raw text → step_splitter → symbolic_recognizer / skill_recognizer
           → parsed_step_builder → ParsedSubmission
  Fallback: openai_student_surface_fallback (LLM-assisted recognition)
"""
