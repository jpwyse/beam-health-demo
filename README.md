# Beam Health Eligibility Assistant – Demo MVP

A demonstration application showcasing Beam Health-style healthcare automation, specifically an **AI-powered Eligibility Assistant** that helps clinic staff understand patient insurance eligibility.

> **📋 Demo Note**: This MVP includes a pre-configured OpenAI API key for immediate testing. No additional API key setup required for review.

## What This Demo Shows

This MVP demonstrates:

1. **Data Ontology**: Raw EMR/EHR JSON data (patients, appointments, insurances) ingested into a canonical Django ORM model
2. **Schedule View**: View and schedule appointments with patient and insurance details
3. **Eligibility Assistant**: AI-powered (GPT) explanations of insurance eligibility, including staff-facing explanations and patient-friendly messages
4. **Patients DataGrid**: Simple patient list using MUI DataGrid

## Architectural Rationale: Ontology-Driven Data Modeling

Based on my conversation with Sas—where he noted that different medical practices often use inconsistent naming conventions and data structures—I introduced a lightweight Palantir-style ontology layer into this demo.

Although a persistent database wasn't strictly required for the exercise, I intentionally mapped the provided JSON files into Django ORM models to demonstrate how heterogeneous practice data can be normalized into a consistent, typed schema (`Patient`, `Appointment`, `InsuranceCoverage`, etc.) that AI agents can reliably reason over.

This ontology serves as a canonical backend layer that:
- **Simplifies ingestion** from diverse EMR sources
- **Preserves provenance** via `raw_source` and `source_system` fields
- **Supports connected workflows** like eligibility explanations

It also maps naturally to Beam's roadmap by enabling agents to scale across practices and EHRs without reworking downstream logic.

**Explicit Assumption:** Entries in `appointments.json` containing a `patient_id` are treated as foreign key references to corresponding records in `patients.json`. Similarly, `insurance.id` maps to `patient.id` to establish coverage relationships.

## Technical Decisions & Trade-offs

| Decision | Rationale | Trade-off |
|----------|-----------|-----------|
| **Django ORM over raw JSON** | Enables validation, relationships, and query optimization; mirrors production patterns | Added complexity for a demo, but demonstrates scalable architecture |
| **django-ninja over DRF** | Faster, type-safe, auto-generates OpenAPI docs; aligns with modern Python (Pydantic) | Less ecosystem maturity than DRF, but better developer experience |
| **SQLite over PostgreSQL** | Zero-config setup for reviewers; schema is Postgres-compatible | No production deployment, but migration path is trivial |
| **GPT-4o-mini over GPT-4o** | 10x cheaper, sufficient for structured eligibility explanations | Slightly less nuanced responses, acceptable for demo scope |
| **Synchronous LLM calls** | Simpler implementation; acceptable latency for single-user demo | Would need async/Celery for production multi-user scenarios |
| **Axios over fetch** | Consistent error handling, request/response interceptors, cleaner syntax | Additional dependency, but standard in production React apps |
| **State-based routing over React Router** | Faster to implement for 2-view demo; reduces bundle size | Not scalable for larger apps; explicit out-of-scope decision |

## Tech Stack

- **Backend**: Python 3.11+, Django 6.0, django-ninja
- **Frontend**: React 19, TypeScript, Material UI (MUI), Axios
- **LLM**: OpenAI GPT-4o-mini
- **Database**: SQLite (development)

## Project Structure

```
beam_health_app/
├── backend/              # Django settings
├── ontology/             # Django app (models, API, services)
│   ├── orm_models.py     # Ontology ORM models
│   ├── schemas.py        # Pydantic schemas
│   ├── services.py       # DataRepository + LLMClient
│   ├── api.py            # django-ninja API router
│   ├── admin.py          # Django admin config
│   └── management/
│       └── commands/
│           └── load_beam_json.py  # ETL command
├── frontend/             # React + TypeScript app
│   ├── src/
│   │   ├── types.ts      # TypeScript interfaces
│   │   ├── services/
│   │   │   └── apiAxios.tsx  # Axios API layer
│   │   ├── components/
│   │   │   ├── ScheduleView.tsx
│   │   │   └── PatientsView.tsx
│   │   ├── App.tsx
│   │   └── index.tsx
│   └── package.json
├── beam_samples/         # Sample JSON data
│   ├── patients.json
│   ├── insurances.json
│   └── appointments.json
├── manage.py
├── requirements.txt
└── .env
```

## Setup Instructions

### Prerequisites

- Python 3.9+ (3.11+ recommended)
- Node.js 16+ (18+ recommended)
- OpenAI API key ([get one here](https://platform.openai.com/api-keys))

### Quick Start (5 minutes)

#### 1. Create Environment Configuration

```bash
# Navigate to project directory
cd beam_health_app

# Copy the example environment file
cp .env.example .env
```

**For Project Review**: The `.env.example` file includes a demo OpenAI API key with usage limits ($5 cap) for easy testing. Simply copy the file as shown above - no additional configuration needed.

**For Production/Your Own Use**: Replace the demo API key in `.env` with your own key from [OpenAI](https://platform.openai.com/api-keys). The demo key will be regenerated after the review period.

#### 2. Backend Setup

```bash
# Create and activate virtual environment
python3 -m venv env
source env/bin/activate  # On Windows: env\Scripts\activate

# Install Python dependencies
pip install -r requirements.txt

# Run database migrations
python manage.py migrate

# Load sample data from JSON files
python manage.py load_beam_json

# (Optional) Create Django admin superuser
python manage.py createsuperuser

# (Optional) Run tests to verify everything works
python manage.py test

# Start backend server
python manage.py runserver
```

The backend API will be available at http://localhost:8000

**API Documentation**: Visit http://localhost:8000/api/docs for interactive API documentation

**Testing**: Run `python manage.py test` to execute the test suite (12 tests covering all API endpoints)

### Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies (if not already done)
npm install

# Start development server
npm start
```

The frontend will be available at http://localhost:3000 and will proxy API requests to http://localhost:8000.

## Demo Flow

1. **Start both servers** (backend on port 8000, frontend on port 3000)
2. **Open http://localhost:3000** in your browser
3. **Schedule View** (default):
   - See color-coded appointment status breakdown at the top of the schedule
   - View appointments list on the left with status chips and eligibility badges
   - Click an appointment to see patient and insurance details on the right
   - For booked/scheduled appointments: Click "Explain Eligibility" to get AI-generated eligibility explanation, then click "Send Email" to simulate sending the patient message (UI only, no actual email sent)
   - For available slots: Click "Schedule Patient" to open a dialog where you can select a patient and optionally preview an email message (UI only, updates appointment status to "scheduled")
4. **Patients View**:
   - Click "Patients" in the left navigation
   - View all patients in a sortable, paginated DataGrid

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/ontology/appointments` | List all appointments |
| GET | `/api/ontology/appointments/{id}` | Get single appointment |
| POST | `/api/ontology/appointments/{id}/eligibility` | Get AI eligibility explanation |
| POST | `/api/ontology/appointments/{id}/schedule` | Schedule patient to appointment |
| GET | `/api/ontology/patients` | List all patients |
| GET | `/api/health` | Health check |

API documentation available at: http://localhost:8000/api/docs

## Sample Data

The demo includes 5 patients, 5 insurance records, and 5 appointments:

- **John Appleseed**: Aetna PPO, Eligible, $20 copay
- **Maya Patel**: Aetna HMO, Ineligible (out-of-network)
- **Carlos Hernandez**: BlueCross Preferred, Eligible, $15 copay
- **Aisha Khan**: Medicare Part B, Eligible, $10 copay
- **Liam O'Connor**: UnitedHealthcare Basic, Ineligible (no office visit coverage)

**Appointments:**
- 3 available slots (displayed with blue status chips)
- 2 booked appointments (Maya Patel, Aisha Khan) (displayed with green status chips)
- Color-coded status indicators: Available (blue), Scheduled (yellow), Booked (green), Completed (indigo), Canceled (red)
- Eligibility badges with icons: Eligible (green check icon), Ineligible (red cancel icon)

## Design Decisions

1. **Ontology Layer**: All data flows through a canonical Django ORM model, demonstrating how diverse EMR data can be normalized
2. **Insurance→Patient Linking**: Assumes `insurance.id == patient.id` for demo simplicity
3. **Appointment→Patient Linking**: Uses `appointment.patient_id == patient.id`
4. **LLM Integration**: Only the Eligibility Assistant uses AI (no clinical note generation)
5. **Write Operations**: Demo includes appointment scheduling functionality; no email sending implemented
6. **Axios API Layer**: All frontend API calls use axios for consistent error handling

## LLM Integration Details

### Prompt Engineering Approach
The eligibility assistant uses a **structured output prompt** that:
1. Provides full context (patient, appointment, insurance) as JSON
2. Requests specific output format (staff explanation, actions, patient message)
3. Handles edge cases explicitly (missing insurance, unknown eligibility)

### Reliability Patterns
- **Graceful degradation**: If OpenAI returns malformed JSON or times out, the system returns a sensible fallback response rather than failing
- **Audit trail**: Every LLM call is logged with timestamp, model, full prompt, and raw response for debugging and compliance
- **Token efficiency**: Context is pre-structured to minimize token usage while maximizing response quality

### Cost Control
- Model: `gpt-4o-mini` (~$0.15/1M input tokens vs $2.50 for gpt-4o)
- Average call: ~800 tokens → ~$0.0001 per eligibility check
- Demo budget: $5 cap ≈ 50,000 eligibility checks

## Environment Variables

The project uses a `.env` file for configuration. See `.env.example` for the template with all available options.

**Required variables:**
- `OPENAI_API_KEY`: Your OpenAI API key ([get one here](https://platform.openai.com/api-keys))

**Optional variables (have sensible defaults):**
- `DEBUG`: Set to `True` for development (default: `True`)
- `SECRET_KEY`: Django secret key (default: development-only key)
- `ALLOWED_HOSTS`: Comma-separated list of allowed hosts (default: `localhost,127.0.0.1`)

See the Quick Start section above for instructions on creating your `.env` file.

## Management Commands

### Load Sample Data

```bash
# Load data from beam_samples/
python manage.py load_beam_json

# Reload data (clear existing first)
python manage.py load_beam_json --clear

# Load from custom directory
python manage.py load_beam_json --data-dir=/path/to/data
```

## Django Admin

Access the Django admin at http://localhost:8000/admin to view and manage:
- Practices
- Patients
- Providers
- Insurance Coverages
- Appointments
- LLM Call Logs

## Extending This Demo

### To add new data sources:
1. Create a new ETL management command
2. Map source fields to the ontology models
3. Set appropriate `source_system` values

### To add new LLM features:
1. Add new methods to `LLMClient` in `services.py`
2. Create new API endpoints in `api.py`
3. Build frontend components to consume them

### To add new frontend views:
1. Create new component in `frontend/src/components/`
2. Add axios API function in `apiAxios.tsx`
3. Add navigation item in `App.tsx`

## Troubleshooting

### Backend Issues

**Import errors or missing packages:**
```bash
pip install -r requirements.txt
```

**Database errors:**
```bash
python manage.py migrate
python manage.py load_beam_json --clear
```

**OpenAI API errors:**
- Check that `OPENAI_API_KEY` is set in `.env`
- Verify API key is valid and has credits

### Frontend Issues

**Module not found errors:**
```bash
cd frontend
npm install
```

**API connection errors:**
- Ensure backend is running on port 8000
- Check `proxy` setting in `package.json` is `"http://localhost:8000"`
- Clear browser cache and restart frontend dev server

**CORS errors:**
- Verify `corsheaders` is in `INSTALLED_APPS`
- Check `CORS_ALLOWED_ORIGINS` includes `http://localhost:3000`

## Testing

The project includes comprehensive backend tests covering all API endpoints and business logic.

### Running Tests

```bash
# Activate virtual environment
source env/bin/activate  # On Windows: env\Scripts\activate

# Run all tests
python manage.py test

# Run with verbose output
python manage.py test --verbosity=2

# Run specific test class
python manage.py test ontology.tests.APITestCase
```

### Test Coverage

The test suite includes **12 tests** covering:

**API Endpoints:**
- ✅ List all appointments
- ✅ Get single appointment by ID
- ✅ Handle appointment not found (404)
- ✅ Schedule patient to appointment
- ✅ Prevent scheduling already booked appointments
- ✅ Handle invalid patient ID
- ✅ List all patients
- ✅ Explain eligibility (mocked LLM)
- ✅ Health check endpoint

**Service Layer:**
- ✅ DataRepository empty state
- ✅ DataRepository appointment lookup
- ✅ DataRepository patient listing

All tests use Django's built-in testing framework with no additional dependencies required.

## Key Features Demonstrated

### Backend
- ✅ Django ORM with abstract base models
- ✅ django-ninja REST API with automatic OpenAPI docs
- ✅ Service layer pattern (DataRepository, LLMClient)
- ✅ ETL management command for data ingestion
- ✅ OpenAI GPT integration with audit logging
- ✅ CORS configuration for development
- ✅ Comprehensive test suite (12 tests, 100% endpoint coverage)

### Frontend
- ✅ React 19 with TypeScript
- ✅ Material UI v7 components
- ✅ Axios API service layer
- ✅ MUI X DataGrid for tabular data
- ✅ Responsive layout with drawer navigation
- ✅ Loading states and error handling
- ✅ Clipboard API integration

## What's NOT in Scope

- ❌ Any LLM features other than Eligibility Assistant
- ❌ React Router (uses simple state-based view switching)
- ❌ Authentication/authorization
- ❌ Email sending (scheduling shows preview but doesn't send)
- ❌ Real-time updates or WebSocket integration
- ❌ Multi-tenancy enforcement
- ❌ Production deployment configuration

## If I Had More Time

### High-Value Additions (4-8 hours each)
- **Batch eligibility checking**: Pre-compute eligibility for all appointments on schedule load, reducing per-click latency
- **WebSocket updates**: Real-time schedule sync when appointments are booked/cancelled
- **Patient search**: Typeahead search in scheduling dialog with debounced API calls
- **Email integration**: Actual SendGrid/SES integration for patient messages (currently UI-only)

### Architectural Improvements
- **Multi-practice support**: Scope all queries by `practice_id`, add practice selector to UI
- **FHIR compatibility**: Map ontology models to FHIR R4 resources for standards compliance
- **Async LLM pipeline**: Celery tasks for eligibility checks with polling/WebSocket for results

### Testing Improvements
- **Frontend tests**: Jest + React Testing Library for component coverage
- **Integration tests**: Playwright E2E for critical user flows
- **LLM response mocking**: Deterministic tests for prompt variations

## Post-Demo Security Checklist

After the review period, complete these security tasks:

- [ ] **Regenerate OpenAI API Key**: Visit [OpenAI Dashboard](https://platform.openai.com/api-keys) and create a new key
- [ ] **Update .env.example**: Replace demo key with placeholder `your-openai-api-key-here`
- [ ] **Verify .gitignore**: Ensure `.env` is never committed to version control
- [ ] **Production SECRET_KEY**: Generate a new Django secret key for any production deployment

## License

This is a demonstration project for educational purposes.

## Questions?

For questions about the implementation or to report issues, please refer to the project documentation or contact the development team.
