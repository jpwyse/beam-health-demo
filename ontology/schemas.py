"""
django-ninja Pydantic schemas for API request/response types.
"""

from typing import Optional, List
from ninja import Schema


class PatientSchema(Schema):
    """Patient data for API responses."""
    id: str
    full_name: str
    dob: str
    phone: Optional[str] = None
    email: Optional[str] = None


class InsuranceSchema(Schema):
    """Insurance coverage data for API responses."""
    id: str
    payer_name: str
    plan_name: Optional[str] = None
    eligible: Optional[bool] = None
    copay_amount: Optional[float] = None
    ineligible_reason: Optional[str] = None


class AppointmentSummarySchema(Schema):
    """
    Appointment summary with nested patient and insurance data.
    Used for the Schedule view.
    """
    id: str
    datetime: str
    status: str
    slot_duration_minutes: int
    reason: Optional[str] = None
    location: Optional[str] = None
    provider: Optional[str] = None
    patient: Optional[PatientSchema] = None
    insurance: Optional[InsuranceSchema] = None


class EligibilityExplanationResponse(Schema):
    """
    Response from the Eligibility Assistant LLM.
    Contains both staff-facing and patient-facing content.
    """
    staff_explanation: str
    recommended_actions: str
    patient_message: str


class PatientListItemSchema(Schema):
    """Simplified patient data for the Patients DataGrid."""
    id: str
    full_name: str
    dob: str
    phone: Optional[str] = None
    email: Optional[str] = None


class ErrorSchema(Schema):
    """Standard error response."""
    error: str
    detail: Optional[str] = None


class ScheduleAppointmentRequest(Schema):
    """Request schema for scheduling a patient to an appointment."""
    patient_id: str


class ScheduleAppointmentResponse(Schema):
    """Response schema for scheduling a patient to an appointment."""
    success: bool
    message: str
    appointment: AppointmentSummarySchema
