# DemoMed Healthcare API Assessment 🔬

This project fetches patient data from the DemoMed assessment API, computes a risk score per patient (blood pressure + temperature + age), identifies alert lists, and can submit the results to the assessment endpoint.

Quick start:

1. Install dependencies:
   python -m pip install -r requirements.txt

2. Run locally (no submission):
   python run_assessment.py --api-key YOUR_API_KEY

3. Run and submit:
   python run_assessment.py --api-key YOUR_API_KEY --submit

Notes:
- The script is defensive: handles 429 and 5xx with exponential backoff and jitter.
- Temperature thresholds: normal <=99.5°F, low fever 99.6-100.9°F, high fever >=101.0°F.
- Data quality issues are flagged when BP is missing/malformed, temperature or age are missing or non-numeric.
