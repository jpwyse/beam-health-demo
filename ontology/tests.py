"""
Tests for the Beam Health Eligibility Assistant API.

Run tests with: python manage.py test
"""

from django.test import TestCase, Client
from unittest.mock import patch, MagicMock
import json

from .orm_models import (
    PracticeModel,
    PatientModel,
    ProviderModel,
    InsuranceCoverageModel,
    AppointmentModel,
)


class APITestCase(TestCase):
    """Test cases for the Beam Health API endpoints."""

    def setUp(self):
        """Set up test data for each test."""
        self.client = Client()

        # Create test practice
        self.practice = PracticeModel.objects.create(
            external_id="practice-1",
            name="Test Clinic",
            source_system="test",
        )

        # Create test provider
        self.provider = ProviderModel.objects.create(
            external_id="provider-1",
            full_name="Dr. Test Provider",
            source_system="test",
        )

        # Create test patient
        self.patient = PatientModel.objects.create(
            external_id="patient-1",
            first_name="John",
            last_name="Doe",
            dob="1990-01-01",
            source_system="test",
        )

        # Create test insurance
        self.insurance = InsuranceCoverageModel.objects.create(
            external_id="insurance-1",
            patient=self.patient,
            payer_name="Test Insurance",
            plan_name="Test Plan",
            eligible=True,
            copay_amount=20.00,
            source_system="test",
        )

        # Create test appointment (booked)
        self.appointment_booked = AppointmentModel.objects.create(
            external_id="appt-1",
            provider=self.provider,
            patient=self.patient,
            start="2025-12-15T10:00:00Z",
            slot_duration_minutes=30,
            status="booked",
            reason="Office Visit",
            source_system="test",
        )

        # Create test appointment (available)
        self.appointment_available = AppointmentModel.objects.create(
            external_id="appt-2",
            provider=self.provider,
            patient=None,
            start="2025-12-15T11:00:00Z",
            slot_duration_minutes=30,
            status="available",
            reason="Office Visit",
            source_system="test",
        )

    def test_list_appointments(self):
        """Test GET /api/ontology/appointments returns all appointments."""
        response = self.client.get("/api/ontology/appointments")
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(len(data), 2)
        self.assertIn("id", data[0])
        self.assertIn("status", data[0])

    def test_get_appointment_by_id(self):
        """Test GET /api/ontology/appointments/{id} returns specific appointment."""
        response = self.client.get(f"/api/ontology/appointments/{self.appointment_booked.external_id}")
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["id"], self.appointment_booked.external_id)
        self.assertEqual(data["status"], "booked")
        self.assertIsNotNone(data["patient"])
        self.assertEqual(data["patient"]["full_name"], "John Doe")

    def test_get_appointment_not_found(self):
        """Test GET /api/ontology/appointments/{id} with invalid ID returns 404."""
        response = self.client.get("/api/ontology/appointments/invalid-id")
        self.assertEqual(response.status_code, 404)

        data = response.json()
        self.assertIn("detail", data)

    def test_schedule_appointment_success(self):
        """Test POST /api/ontology/appointments/{id}/schedule successfully schedules patient."""
        payload = {"patient_id": self.patient.external_id}
        response = self.client.post(
            f"/api/ontology/appointments/{self.appointment_available.external_id}/schedule",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertTrue(data["success"])
        self.assertIn("successfully scheduled", data["message"])

        # Verify appointment was updated in database
        self.appointment_available.refresh_from_db()
        self.assertEqual(self.appointment_available.status, "scheduled")
        self.assertEqual(self.appointment_available.patient, self.patient)

    def test_schedule_appointment_already_booked(self):
        """Test scheduling an already booked appointment returns 400."""
        payload = {"patient_id": self.patient.external_id}
        response = self.client.post(
            f"/api/ontology/appointments/{self.appointment_booked.external_id}/schedule",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

        data = response.json()
        self.assertIn("already scheduled", data["detail"])

    def test_schedule_appointment_invalid_patient(self):
        """Test scheduling with invalid patient ID returns 404."""
        payload = {"patient_id": "invalid-patient-id"}
        response = self.client.post(
            f"/api/ontology/appointments/{self.appointment_available.external_id}/schedule",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)

    def test_list_patients(self):
        """Test GET /api/ontology/patients returns all patients."""
        response = self.client.get("/api/ontology/patients")
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["full_name"], "John Doe")
        self.assertEqual(data[0]["dob"], "1990-01-01")

    @patch("ontology.api._llm.explain_eligibility")
    def test_explain_eligibility_success(self, mock_explain):
        """Test POST /api/ontology/appointments/{id}/eligibility returns AI explanation."""
        # Mock the LLM response (must match EligibilityExplanationResponse schema)
        from ontology.schemas import EligibilityExplanationResponse
        mock_explain.return_value = EligibilityExplanationResponse(
            staff_explanation="Patient is eligible for the visit.",
            recommended_actions="Collect $20 copay at check-in",
            patient_message="Your visit is covered. Please bring $20 copay.",
        )

        response = self.client.post(
            f"/api/ontology/appointments/{self.appointment_booked.external_id}/eligibility"
        )
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertIn("staff_explanation", data)
        self.assertIn("recommended_actions", data)
        self.assertIn("patient_message", data)
        self.assertEqual(data["staff_explanation"], "Patient is eligible for the visit.")
        self.assertEqual(data["recommended_actions"], "Collect $20 copay at check-in")
        self.assertEqual(data["patient_message"], "Your visit is covered. Please bring $20 copay.")

    def test_health_check(self):
        """Test GET /api/health returns healthy status."""
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)

        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], "Beam Health Eligibility Assistant API")


class DataRepositoryTestCase(TestCase):
    """Test cases for the DataRepository service layer."""

    def setUp(self):
        """Set up test data."""
        from .services import DataRepository

        self.repo = DataRepository()

        # Create minimal test data
        self.practice = PracticeModel.objects.create(
            external_id="practice-test",
            name="Test Practice",
            source_system="test",
        )

        self.patient = PatientModel.objects.create(
            external_id="patient-test",
            first_name="Jane",
            last_name="Smith",
            dob="1985-05-15",
            source_system="test",
        )

    def test_get_appointments_empty(self):
        """Test getting appointments when none exist."""
        appointments = self.repo.get_appointments()
        self.assertEqual(len(appointments), 0)

    def test_get_appointment_by_external_id_not_found(self):
        """Test getting appointment with invalid ID returns None."""
        result = self.repo.get_appointment_by_external_id("nonexistent-id")
        self.assertIsNone(result)

    def test_get_patients(self):
        """Test getting all patients."""
        patients = self.repo.get_patients()
        self.assertEqual(len(patients), 1)
        self.assertEqual(patients[0].full_name, "Jane Smith")
