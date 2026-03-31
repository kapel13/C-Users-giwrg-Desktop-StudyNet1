"""
DTOs and outcome codes for teacher path generation results.

STATUS: Unchanged from prototype_v2.
SOURCE: prototype_v2/path_discovery/application/dto.py

Contains:
  TeacherPathGenerationOutcomeCode  enum: READY | WEAK | FALLBACK | GUARDED
  TeacherPathPreparationStatus      enum: READY | WEAK | FALLBACK | GUARDED
  TeacherPathGenerationIssue        (code, message, severity)
  TeacherPathPreview                (index, step_count, summary)
  TeacherPathGenerationResult       stable application-facing result contract
"""
