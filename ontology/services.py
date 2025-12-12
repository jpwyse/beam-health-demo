"""
Service layer for data access and LLM integration.

DataRepository: Handles all ORM queries and builds API response objects.
LLMClient: Handles OpenAI API calls for the Eligibility Assistant.
"""

import json
import logging
import os
from typing import List, Optional

from openai import OpenAI

from .orm_models import (
    AppointmentModel,
    PatientModel,
    InsuranceCoverageModel,
    LLMCallLog,
)
from .schemas import (
    AppointmentSummarySchema,
    PatientSchema,
    InsuranceSchema,
    EligibilityExplanationResponse,
    PatientListItemSchema,
)

logger = logging.getLogger(__name__)


class DataRepository:
    """
    Repository for accessing ontology data from the ORM.

    Provides clean interfaces for the API layer to fetch
    appointments, patients, and related data.
    """

    def get_appointments(self) -> List[AppointmentSummarySchema]:
        """
        Get all appointments with patient and insurance data.
        Ordered by start time.
        """
        appointments = (
            AppointmentModel.objects
            .select_related("patient", "provider")
            .prefetch_related("patient__coverages")
            .order_by("start")
        )
        return [self._build_appointment_summary(a) for a in appointments]

    def get_appointment_by_external_id(
        self, external_id: str
    ) -> Optional[AppointmentSummarySchema]:
        """Get a single appointment by its external ID."""
        try:
            appointment = (
                AppointmentModel.objects
                .select_related("patient", "provider")
                .prefetch_related("patient__coverages")
                .get(external_id=str(external_id))
            )
        except AppointmentModel.DoesNotExist:
            return None
        return self._build_appointment_summary(appointment)

    def _build_appointment_summary(
        self, appointment: AppointmentModel
    ) -> AppointmentSummarySchema:
        """Build an AppointmentSummarySchema from an ORM model."""
        patient = appointment.patient

        # Build patient schema if patient exists
        patient_schema = None
        if patient:
            patient_schema = PatientSchema(
                id=str(patient.external_id),
                full_name=patient.full_name,
                dob=str(patient.dob) if patient.dob else "",
                phone=patient.phone,
                email=patient.email,
            )

        # Build insurance schema if patient has coverage
        insurance_schema = None
        if patient and patient.coverages.exists():
            coverage: InsuranceCoverageModel = patient.coverages.first()
            insurance_schema = InsuranceSchema(
                id=str(coverage.external_id),
                payer_name=coverage.payer_name,
                plan_name=coverage.plan_name,
                eligible=coverage.eligible,
                copay_amount=float(coverage.copay_amount) if coverage.copay_amount else None,
                ineligible_reason=coverage.ineligible_reason,
            )

        # Get provider name if exists
        provider_name = appointment.provider.full_name if appointment.provider else None

        return AppointmentSummarySchema(
            id=str(appointment.external_id),
            datetime=appointment.start.isoformat() if appointment.start else "",
            status=appointment.status,
            slot_duration_minutes=appointment.slot_duration_minutes,
            reason=appointment.reason,
            location=appointment.location,
            provider=provider_name,
            patient=patient_schema,
            insurance=insurance_schema,
        )

    def get_patients(self) -> List[PatientListItemSchema]:
        """Get all patients for the Patients DataGrid."""
        patients = PatientModel.objects.order_by("last_name", "first_name")
        return [
            PatientListItemSchema(
                id=str(p.external_id),
                full_name=p.full_name,
                dob=str(p.dob) if p.dob else "",
                phone=p.phone,
                email=p.email,
            )
            for p in patients
        ]

    def schedule_patient_to_appointment(
        self, appointment_id: str, patient_id: str
    ) -> Optional[AppointmentSummarySchema]:
        """
        Schedule a patient to an available appointment slot.

        Updates the appointment with the patient and changes status to 'scheduled'.

        Args:
            appointment_id: External ID of the appointment
            patient_id: External ID of the patient to schedule

        Returns:
            Updated AppointmentSummarySchema or None if appointment/patient not found
        """
        try:
            # Get the appointment
            appointment = AppointmentModel.objects.get(external_id=str(appointment_id))

            # Get the patient
            patient = PatientModel.objects.get(external_id=str(patient_id))

            # Update the appointment
            appointment.patient = patient
            appointment.status = "scheduled"
            appointment.save()

            # Return the updated appointment summary
            return self.get_appointment_by_external_id(appointment_id)

        except (AppointmentModel.DoesNotExist, PatientModel.DoesNotExist):
            return None


class LLMClient:
    """
    Client for OpenAI LLM API calls.

    Currently implements only the Eligibility Assistant feature.
    All calls are logged to LLMCallLog for audit purposes.
    """

    def __init__(self, model: str = "gpt-4o-mini"):
        """
        Initialize the LLM client.

        Args:
            model: OpenAI model to use (default: gpt-4o-mini for cost efficiency)

        Raises:
            ValueError: If OPENAI_API_KEY is not found in environment variables
        """
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY not found in environment variables. "
                "Please set it in your .env file or environment."
            )

        self.client = OpenAI(api_key=api_key)
        self.model = model
        logger.info(f"LLMClient initialized with model: {model}")

    def _call_model(self, prompt: str) -> str:
        """Make a synchronous call to the OpenAI API."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
                max_tokens=1000,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI API call failed: {e}")
            raise

    def explain_eligibility(
        self, appointment: AppointmentSummarySchema
    ) -> EligibilityExplanationResponse:
        """
        Generate an eligibility explanation for an appointment.

        This is the core Eligibility Assistant feature. It takes appointment,
        patient, and insurance data and generates:
        1. A staff-facing explanation
        2. Recommended next actions
        3. A patient-friendly message

        Args:
            appointment: AppointmentSummarySchema with patient and insurance data

        Returns:
            EligibilityExplanationResponse with staff_explanation,
            recommended_actions, and patient_message
        """
        patient = appointment.patient
        insurance = appointment.insurance

        # Build context object for the prompt
        context = {
            "patient": {
                "id": patient.id if patient else None,
                "name": patient.full_name if patient else None,
                "dob": patient.dob if patient else None,
            },
            "appointment": {
                "id": appointment.id,
                "datetime": appointment.datetime,
                "status": appointment.status,
                "reason": appointment.reason,
                "location": appointment.location,
                "provider": appointment.provider,
            },
            "insurance": {
                "present": insurance is not None,
                "payer_name": insurance.payer_name if insurance else None,
                "plan_name": insurance.plan_name if insurance else None,
                "eligible": insurance.eligible if insurance else None,
                "copay_amount": insurance.copay_amount if insurance else None,
                "ineligible_reason": insurance.ineligible_reason if insurance else None,
            },
        }

        prompt = f"""You are an AI assistant helping a small medical practice understand insurance eligibility.

You will receive structured data about a patient, their appointment, and their insurance coverage.

Your task is to generate THREE things:
1. **staff_explanation**: A clear, concise explanation for clinic staff about this patient's insurance eligibility status. Include relevant details about coverage, copay, or why they may not be eligible.

2. **recommended_actions**: Specific steps the staff should take next (e.g., verify coverage, collect copay, contact patient about insurance issues, etc.)

3. **patient_message**: A short, friendly message (suitable for SMS or email) that could be sent to the patient about their upcoming appointment. If there are insurance issues, politely mention they may need to update their information or discuss payment options.

IMPORTANT: You MUST return ONLY valid JSON with this exact structure:
{{
  "staff_explanation": "string",
  "recommended_actions": "string",
  "patient_message": "string"
}}

Do NOT include any text outside the JSON.
Do NOT include markdown code fences.

If information is missing, clearly state what is unknown in your response.

Here is the patient/appointment/insurance data:

{json.dumps(context, indent=2)}
"""

        # Call the LLM
        raw_response = self._call_model(prompt)

        # Log the call (best-effort, non-blocking)
        self._log_call(appointment.id, prompt, raw_response)

        # Parse the response
        return self._parse_eligibility_response(raw_response)

    def _parse_eligibility_response(
        self, raw_response: str
    ) -> EligibilityExplanationResponse:
        """Parse the LLM response into a structured schema."""
        try:
            # Clean up potential markdown code fences
            cleaned = raw_response.strip()
            if cleaned.startswith("```"):
                # Remove code fence markers
                lines = cleaned.split("\n")
                lines = [l for l in lines if not l.strip().startswith("```")]
                cleaned = "\n".join(lines)

            data = json.loads(cleaned)

            return EligibilityExplanationResponse(
                staff_explanation=data.get("staff_explanation", ""),
                recommended_actions=data.get("recommended_actions", ""),
                patient_message=data.get("patient_message", ""),
            )
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response: {e}\nRaw: {raw_response}")
            # Return a fallback response
            return EligibilityExplanationResponse(
                staff_explanation=(
                    "Unable to generate eligibility explanation automatically. "
                    "Please review the insurance information manually."
                ),
                recommended_actions=(
                    "1. Verify coverage status with the insurance payer\n"
                    "2. Confirm patient information is up to date\n"
                    "3. Contact the patient if there are any issues"
                ),
                patient_message=(
                    "Hi! We're reviewing your insurance information ahead of your "
                    "upcoming appointment. We may reach out if we need any updates. "
                    "Thank you!"
                ),
            )

    def _log_call(self, appointment_id: str, prompt: str, response: str) -> None:
        """Log the LLM call for audit purposes."""
        try:
            appointment = AppointmentModel.objects.filter(
                external_id=str(appointment_id)
            ).first()

            LLMCallLog.objects.create(
                appointment=appointment,
                call_type="eligibility",
                model=self.model,
                prompt=prompt,
                response=response,
            )
        except Exception as e:
            # Don't let logging failures break the main flow
            logger.warning(f"Failed to log LLM call: {e}")
