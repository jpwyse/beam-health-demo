"""
Ontology ORM Models for Beam Health Eligibility Assistant.

This module defines the canonical data model (ontology) that transforms
raw EMR/EHR JSON data into structured, queryable Django ORM entities.

Key Design Principles:
- All entities inherit from OntologyEntity (except LLMCallLog)
- external_id preserves the original source system ID
- raw_source stores the complete original JSON for lineage/debugging
- ontology_label provides semantic categorization
"""

from django.db import models


class OntologyEntity(models.Model):
    """
    Abstract base class for all ontology entities.

    Provides common fields for tracking data lineage and source system identity.
    """
    external_id = models.CharField(
        max_length=64,
        db_index=True,
        help_text="Original ID from source system (e.g., EMR patient ID)"
    )
    source_system = models.CharField(
        max_length=64,
        default="beam_json",
        help_text="Identifier for the data source (e.g., 'beam_json', 'epic', 'athena')"
    )
    raw_source = models.JSONField(
        blank=True,
        null=True,
        help_text="Complete original JSON object for audit/debugging"
    )
    ontology_label = models.CharField(
        max_length=64,
        default="Entity",
        help_text="Semantic label for this entity type"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PracticeModel(OntologyEntity):
    """
    Represents a medical practice/clinic (multi-tenant support).
    """
    name = models.CharField(max_length=255)

    class Meta:
        verbose_name = "Practice"
        verbose_name_plural = "Practices"
        unique_together = [['external_id', 'source_system']]

    def __str__(self):
        return self.name


class PatientModel(OntologyEntity):
    """
    Canonical patient entity with demographics.
    """
    practice = models.ForeignKey(
        PracticeModel,
        on_delete=models.CASCADE,
        related_name="patients",
        null=True,
        blank=True,
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    dob = models.DateField(help_text="Date of birth")
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True, null=True)
    gender = models.CharField(max_length=20, blank=True, null=True)

    class Meta:
        verbose_name = "Patient"
        verbose_name_plural = "Patients"
        unique_together = [['external_id', 'source_system']]

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class ProviderModel(OntologyEntity):
    """
    Represents a healthcare provider (doctor, nurse practitioner, etc.).

    Note: Not populated by current beam_samples JSON but included for
    extensibility and realistic ontology design.
    """
    full_name = models.CharField(max_length=255)
    specialty = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        verbose_name = "Provider"
        verbose_name_plural = "Providers"
        unique_together = [['external_id', 'source_system']]

    def __str__(self):
        return self.full_name


class InsuranceCoverageModel(OntologyEntity):
    """
    Canonical insurance coverage entity.

    Fields are mapped from the actual beam_samples/insurances.json structure:
    - payer_name: from "payer"
    - plan_name: from "plan"
    - eligible: from "eligible"
    - copay_amount: from "coPay" (stored as Decimal)
    - ineligible_reason: from "reason" (when eligible=false)

    Linking: insurance.id == patient.id (by convention for this demo)
    """
    patient = models.ForeignKey(
        PatientModel,
        on_delete=models.CASCADE,
        related_name="coverages",
        null=True,
        blank=True,
        help_text="Linked patient (insurance.id == patient.id)"
    )
    payer_name = models.CharField(
        max_length=255,
        help_text="Insurance payer name (e.g., 'Aetna', 'BlueCross')"
    )
    plan_name = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Plan type (e.g., 'PPO', 'HMO', 'Part B')"
    )
    eligible = models.BooleanField(
        blank=True,
        null=True,
        help_text="Whether the patient is eligible for coverage"
    )
    copay_amount = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        blank=True,
        null=True,
        help_text="Copay amount in dollars (e.g., 20.00)"
    )
    ineligible_reason = models.CharField(
        max_length=512,
        blank=True,
        null=True,
        help_text="Reason for ineligibility (when eligible=false)"
    )

    class Meta:
        verbose_name = "Insurance Coverage"
        verbose_name_plural = "Insurance Coverages"
        unique_together = [['external_id', 'source_system']]

    def __str__(self):
        plan_str = f" - {self.plan_name}" if self.plan_name else ""
        return f"{self.payer_name}{plan_str}"

    @property
    def display_summary(self) -> str:
        """Human-readable summary for UI display."""
        status = "Eligible" if self.eligible else "Ineligible"
        copay_str = f", Copay: ${self.copay_amount}" if self.copay_amount else ""
        return f"{self.payer_name} {self.plan_name or ''} – {status}{copay_str}".strip()


class AppointmentModel(OntologyEntity):
    """
    Canonical appointment/scheduling entity.
    """
    STATUS_CHOICES = [
        ("available", "Available"),
        ("booked", "Booked"),
        ("scheduled", "Scheduled"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
        ("noshow", "No Show"),
    ]

    patient = models.ForeignKey(
        PatientModel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="appointments",
        help_text="Linked patient (from appointment.patient_id)"
    )
    provider = models.ForeignKey(
        ProviderModel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="appointments",
    )
    start = models.DateTimeField(help_text="Appointment start time")
    slot_duration_minutes = models.IntegerField(
        default=30,
        help_text="Duration in minutes"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="booked"
    )
    reason = models.TextField(
        blank=True,
        null=True,
        help_text="Reason for visit"
    )
    location = models.CharField(
        max_length=255,
        blank=True,
        null=True
    )

    class Meta:
        verbose_name = "Appointment"
        verbose_name_plural = "Appointments"
        unique_together = [['external_id', 'source_system']]
        ordering = ['start']

    def __str__(self):
        patient_name = self.patient.full_name if self.patient else "Available"
        return f"Appt {self.external_id} - {self.start.strftime('%Y-%m-%d %H:%M')} - {patient_name}"


class LLMCallLog(models.Model):
    """
    Audit log for LLM API calls (Eligibility Assistant).

    Note: Does NOT inherit from OntologyEntity since it's internal audit data,
    not clinical/operational data from external systems.
    """
    created_at = models.DateTimeField(auto_now_add=True)
    appointment = models.ForeignKey(
        AppointmentModel,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="llm_calls",
    )
    call_type = models.CharField(
        max_length=50,
        help_text="Type of LLM call (e.g., 'eligibility')"
    )
    model = models.CharField(
        max_length=100,
        help_text="Model used (e.g., 'gpt-4o-mini')"
    )
    prompt = models.TextField(help_text="Full prompt sent to LLM")
    response = models.TextField(help_text="Raw response from LLM")

    class Meta:
        verbose_name = "LLM Call Log"
        verbose_name_plural = "LLM Call Logs"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.call_type} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
