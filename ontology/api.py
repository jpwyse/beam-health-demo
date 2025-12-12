"""
django-ninja API router for the Beam Health Eligibility Assistant.

Endpoints:
- GET  /api/ontology/appointments          - List all appointments
- GET  /api/ontology/appointments/{id}     - Get single appointment
- POST /api/ontology/appointments/{id}/eligibility - Get eligibility explanation
- POST /api/ontology/appointments/{id}/schedule    - Schedule patient to appointment
- GET  /api/ontology/patients              - List all patients
"""

from typing import List

from ninja import NinjaAPI, Router
from ninja.errors import HttpError

from .services import DataRepository, LLMClient
from .schemas import (
    AppointmentSummarySchema,
    EligibilityExplanationResponse,
    PatientListItemSchema,
    ErrorSchema,
    ScheduleAppointmentRequest,
    ScheduleAppointmentResponse,
)

# Create the main API instance
api = NinjaAPI(
    title="Beam Health Eligibility Assistant API",
    version="1.0.0",
    description="API for the Beam Health Eligibility Assistant demo application.",
)

# Create router for ontology endpoints
router = Router(tags=["Ontology"])

# Initialize services
_repo = DataRepository()
_llm = LLMClient()


@router.get(
    "/appointments",
    response=List[AppointmentSummarySchema],
    summary="List all appointments",
    description="Returns all appointments with patient and insurance data.",
)
def list_appointments(request):
    """Get all appointments ordered by start time."""
    return _repo.get_appointments()


@router.get(
    "/appointments/{appointment_id}",
    response={200: AppointmentSummarySchema, 404: ErrorSchema},
    summary="Get appointment by ID",
    description="Returns a single appointment with patient and insurance data.",
)
def get_appointment(request, appointment_id: str):
    """Get a specific appointment by its external ID."""
    appointment = _repo.get_appointment_by_external_id(appointment_id)
    if not appointment:
        raise HttpError(404, f"Appointment '{appointment_id}' not found")
    return appointment


@router.post(
    "/appointments/{appointment_id}/eligibility",
    response={200: EligibilityExplanationResponse, 404: ErrorSchema},
    summary="Get eligibility explanation",
    description=(
        "Uses AI to generate an eligibility explanation for the appointment's "
        "patient and insurance. Returns staff explanation, recommended actions, "
        "and a patient-friendly message."
    ),
)
def explain_eligibility(request, appointment_id: str):
    """
    Generate an AI-powered eligibility explanation.

    This is the core Eligibility Assistant feature.
    """
    appointment = _repo.get_appointment_by_external_id(appointment_id)
    if not appointment:
        raise HttpError(404, f"Appointment '{appointment_id}' not found")

    return _llm.explain_eligibility(appointment)


@router.get(
    "/patients",
    response=List[PatientListItemSchema],
    summary="List all patients",
    description="Returns all patients for the Patients DataGrid view.",
)
def list_patients(request):
    """Get all patients ordered by last name, first name."""
    return _repo.get_patients()


@router.post(
    "/appointments/{appointment_id}/schedule",
    response={200: ScheduleAppointmentResponse, 404: ErrorSchema, 400: ErrorSchema},
    summary="Schedule patient to appointment",
    description=(
        "Assigns a patient to an available appointment slot. "
        "Updates the appointment status to 'scheduled' and links the patient's insurance data."
    ),
)
def schedule_appointment(request, appointment_id: str, payload: ScheduleAppointmentRequest):
    """
    Schedule a patient to an available appointment slot.

    This endpoint:
    1. Validates the appointment exists and is available
    2. Validates the patient exists
    3. Updates the appointment with the patient
    4. Changes status from 'available' to 'scheduled'
    5. Automatically links patient's insurance data
    """
    # Check if appointment exists
    appointment = _repo.get_appointment_by_external_id(appointment_id)
    if not appointment:
        raise HttpError(404, f"Appointment '{appointment_id}' not found")

    # Check if appointment is available
    if appointment.patient is not None:
        raise HttpError(
            400,
            f"Appointment '{appointment_id}' is already scheduled with a patient"
        )

    # Schedule the patient
    updated_appointment = _repo.schedule_patient_to_appointment(
        appointment_id, payload.patient_id
    )

    if not updated_appointment:
        raise HttpError(404, f"Patient '{payload.patient_id}' not found")

    return ScheduleAppointmentResponse(
        success=True,
        message=f"Patient successfully scheduled for appointment on {updated_appointment.datetime}",
        appointment=updated_appointment,
    )


# Health check endpoint (on main API, not router)
@api.get(
    "/health",
    tags=["System"],
    summary="Health check",
)
def health_check(request):
    """Simple health check endpoint."""
    return {"status": "healthy", "service": "Beam Health Eligibility Assistant API"}


# Register the router
api.add_router("/ontology/", router)
