"""
ETL Management Command: Load Beam JSON files into ontology models.

Usage:
    python manage.py load_beam_json

This command reads JSON files from beam_samples/ and populates the
ontology models with canonical entities.

Data Linking Logic:
- Insurance → Patient: insurance.id == patient.id
- Appointment → Patient: appointment.patient_id == patient.id
"""

import json
import logging
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from ontology.orm_models import (
    PracticeModel,
    PatientModel,
    InsuranceCoverageModel,
    AppointmentModel,
)

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Load Beam JSON files (patients, insurances, appointments) into ontology models."

    def add_arguments(self, parser):
        parser.add_argument(
            '--data-dir',
            type=str,
            default='beam_samples',
            help='Directory containing JSON files (default: beam_samples)'
        )
        parser.add_argument(
            '--clear',
            action='store_true',
            help='Clear existing data before loading'
        )

    def handle(self, *args, **options):
        data_dir = Path(options['data_dir'])

        if not data_dir.exists():
            self.stderr.write(self.style.ERROR(f"Data directory not found: {data_dir}"))
            return

        # Define file paths
        patients_path = data_dir / "patients.json"
        insurances_path = data_dir / "insurances.json"
        appointments_path = data_dir / "appointments.json"

        # Validate files exist
        for path in [patients_path, insurances_path, appointments_path]:
            if not path.exists():
                self.stderr.write(self.style.ERROR(f"File not found: {path}"))
                return

        # Load JSON data
        self.stdout.write("Loading JSON files...")

        with patients_path.open() as f:
            patients_data = json.load(f)
        self.stdout.write(f"  - patients.json: {len(patients_data)} records")

        with insurances_path.open() as f:
            insurances_data = json.load(f)
        self.stdout.write(f"  - insurances.json: {len(insurances_data)} records")

        with appointments_path.open() as f:
            appointments_data = json.load(f)
        self.stdout.write(f"  - appointments.json: {len(appointments_data)} records")

        # Process data within transaction
        with transaction.atomic():
            if options['clear']:
                self.stdout.write("Clearing existing data...")
                AppointmentModel.objects.filter(source_system="beam_json").delete()
                InsuranceCoverageModel.objects.filter(source_system="beam_json").delete()
                PatientModel.objects.filter(source_system="beam_json").delete()
                PracticeModel.objects.filter(source_system="beam_json").delete()

            # Create/get practice
            practice = self._get_or_create_practice()

            # Load in order: patients → insurances → appointments
            # (insurances and appointments depend on patients existing)
            patient_count = self._load_patients(patients_data, practice)
            insurance_count = self._load_insurances(insurances_data)
            appointment_count = self._load_appointments(appointments_data)

        self.stdout.write(self.style.SUCCESS(
            f"\nBeam JSON data loaded successfully!\n"
            f"  - Practice: {practice.name}\n"
            f"  - Patients: {patient_count}\n"
            f"  - Insurance Coverages: {insurance_count}\n"
            f"  - Appointments: {appointment_count}"
        ))

    def _get_or_create_practice(self) -> PracticeModel:
        """Get or create the demo practice."""
        practice, created = PracticeModel.objects.get_or_create(
            external_id="demo_practice",
            source_system="beam_json",
            defaults={
                "name": "Beam Demo Clinic",
                "ontology_label": "Practice",
                "raw_source": {"name": "Beam Demo Clinic"},
            },
        )
        action = "Created" if created else "Found existing"
        self.stdout.write(f"  {action} practice: {practice.name}")
        return practice

    def _load_patients(self, patients_data: list, practice: PracticeModel) -> int:
        """Load patient records from JSON."""
        self.stdout.write("\nLoading patients...")
        count = 0

        for p in patients_data:
            patient, created = PatientModel.objects.update_or_create(
                external_id=str(p["id"]),
                source_system="beam_json",
                defaults={
                    "practice": practice,
                    "first_name": p.get("first_name", ""),
                    "last_name": p.get("last_name", ""),
                    "dob": p.get("dob", "1900-01-01"),
                    "email": p.get("email"),
                    "phone": p.get("phone"),
                    "gender": p.get("gender"),
                    "ontology_label": "Patient",
                    "raw_source": p,
                },
            )
            action = "Created" if created else "Updated"
            self.stdout.write(f"    {action}: {patient.full_name} (ID: {patient.external_id})")
            count += 1

        return count

    def _load_insurances(self, insurances_data: list) -> int:
        """
        Load insurance coverage records from JSON.

        Linking logic: insurance.id == patient.id
        """
        self.stdout.write("\nLoading insurance coverages...")

        # Build lookup map for patients by external_id
        patients_by_external_id = {
            p.external_id: p for p in PatientModel.objects.filter(source_system="beam_json")
        }

        count = 0
        for ins in insurances_data:
            insurance_external_id = str(ins["id"])

            # Link insurance to patient where insurance.id == patient.id
            patient = patients_by_external_id.get(insurance_external_id)

            if not patient:
                logger.warning(
                    f"No patient found for insurance ID {insurance_external_id}. "
                    f"Insurance will be created without patient link."
                )

            # Convert coPay to Decimal
            copay_value = ins.get("coPay")
            copay_amount = Decimal(str(copay_value)) if copay_value is not None else None

            coverage, created = InsuranceCoverageModel.objects.update_or_create(
                external_id=insurance_external_id,
                source_system="beam_json",
                defaults={
                    "patient": patient,
                    "payer_name": ins.get("payer", ""),
                    "plan_name": ins.get("plan", ""),
                    "eligible": ins.get("eligible"),
                    "copay_amount": copay_amount,
                    "ineligible_reason": ins.get("reason"),
                    "ontology_label": "InsuranceCoverage",
                    "raw_source": ins,
                },
            )

            action = "Created" if created else "Updated"
            patient_name = patient.full_name if patient else "No patient"
            eligible_str = "Eligible" if coverage.eligible else "Ineligible"
            self.stdout.write(
                f"    {action}: {coverage.payer_name} {coverage.plan_name} "
                f"({eligible_str}) → {patient_name}"
            )
            count += 1

        return count

    def _load_appointments(self, appointments_data: list) -> int:
        """
        Load appointment records from JSON.

        Linking logic: appointment.patient_id == patient.id (external_id)
        """
        self.stdout.write("\nLoading appointments...")

        # Build lookup map for patients by external_id
        patients_by_external_id = {
            p.external_id: p for p in PatientModel.objects.filter(source_system="beam_json")
        }

        count = 0
        for a in appointments_data:
            appointment_external_id = str(a["id"])

            # Link appointment to patient via patient_id field
            patient = None
            patient_id = a.get("patient_id")
            if patient_id is not None:
                patient = patients_by_external_id.get(str(patient_id))
                if not patient:
                    logger.warning(
                        f"No patient found for appointment {appointment_external_id} "
                        f"with patient_id {patient_id}"
                    )

            appointment, created = AppointmentModel.objects.update_or_create(
                external_id=appointment_external_id,
                source_system="beam_json",
                defaults={
                    "patient": patient,
                    "start": a.get("start"),
                    "slot_duration_minutes": a.get("slot_duration", 30),
                    "status": a.get("status", "booked"),
                    "reason": a.get("reason"),
                    "location": a.get("location"),
                    "ontology_label": "Appointment",
                    "raw_source": a,
                },
            )

            action = "Created" if created else "Updated"
            patient_name = patient.full_name if patient else "Available"
            self.stdout.write(
                f"    {action}: Appt {appointment_external_id} at {a.get('start')} "
                f"[{a.get('status')}] → {patient_name}"
            )
            count += 1

        return count
