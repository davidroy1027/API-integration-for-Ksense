from __future__ import annotations
import argparse
import os
import time
import json
import random
from typing import Dict, List, Optional, Tuple
import requests

BASE_URL = "https://assessment.ksensetech.com"
DEFAULT_API_KEY = os.getenv('DEMO_API_KEY', 'ak_94c95892df59144003e101520745876ebbdfbaf92f7fe5be')

# Retry settings
MAX_RETRIES = 6
BACKOFF_BASE = 0.5

# --- Utilities ---

def request_with_retries(method: str, url: str, headers: Dict[str, str], params: Dict = None, json_data: Dict = None) -> requests.Response:
    attempt = 0
    while True:
        try:
            if method.upper() == 'GET':
                r = requests.get(url, headers=headers, params=params, timeout=10)
            else:
                r = requests.post(url, headers=headers, json=json_data, timeout=15)
        except requests.RequestException as exc:
            attempt += 1
            if attempt > MAX_RETRIES:
                raise
            sleep = BACKOFF_BASE * (2 ** (attempt - 1)) + random.random() * 0.1
            time.sleep(sleep)
            continue

        # handle rate limiting and server errors
        if r.status_code in (429, 500, 502, 503, 504):
            attempt += 1
            if attempt > MAX_RETRIES:
                r.raise_for_status()
            # exponential backoff with jitter
            sleep = BACKOFF_BASE * (2 ** (attempt - 1)) + random.random() * 0.5
            time.sleep(sleep)
            continue

        return r

# --- Parsing functions ---

def parse_blood_pressure(bp_raw: Optional[str]) -> Tuple[Optional[int], Optional[int]]:

    if not bp_raw:
        return (None, None)
    try:
        s = bp_raw.strip()
        # Remove units
        for token in ['mmhg', 'mm Hg', 'mmHg']:
            s = s.replace(token, '')
        s = s.replace(' ', '')
        if '/' not in s:
            return (None, None)
        parts = s.split('/')
        if len(parts) != 2:
            return (None, None)
        sys_part, dia_part = parts
        if not sys_part or not dia_part:
            return (None, None)
        systolic = int(sys_part)
        diastolic = int(dia_part)
        return (systolic, diastolic)
    except Exception:
        return (None, None)


def score_bp(systolic: Optional[int], diastolic: Optional[int]) -> int:
    # Invalid/missing data
    if systolic is None or diastolic is None:
        return 0
    # Use higher risk if different categories
    # Normal (S < 120 AND D < 80): 1
    if systolic < 120 and diastolic < 80:
        return 1
    # Elevated (120-129 AND D <80): 2
    if 120 <= systolic <= 129 and diastolic < 80:
        return 2
    # Stage 1 (130-139 OR 80-89): 3
    if (130 <= systolic <= 139) or (80 <= diastolic <= 89):
        return 3
    # Stage 2 (>=140 OR >=90): 4
    if systolic >= 140 or diastolic >= 90:
        return 4
    # default
    return 0


def parse_temperature(temp_raw: Optional[object]) -> Optional[float]:
    if temp_raw is None:
        return None
    try:
        # Accept numbers, strings (e.g., "98.6"), but reject non-numeric words
        t = float(str(temp_raw).strip())
        return t
    except Exception:
        return None


def score_temperature(temp_f: Optional[float]) -> int:
    if temp_f is None:
        return 0
    # Interpreting the prompt: Low Fever 99.6-100.9 -> 1 point, High Fever >= 101.0 -> 2 points
    if temp_f <= 99.5:
        return 0
    if 99.6 <= temp_f <= 100.9:
        return 1
    if temp_f >= 101.0:
        return 2
    return 0


def parse_age(age_raw: Optional[object]) -> Optional[int]:
    if age_raw is None:
        return None
    try:
        # Accept ints or numeric strings
        age = int(str(age_raw).strip())
        return age
    except Exception:
        return None


def score_age(age: Optional[int]) -> int:
    if age is None:
        return 0
    if age < 40:
        return 1
    if 40 <= age <= 65:
        return 1
    if age > 65:
        return 2
    return 0

# --- Core processing ---

def process_patient(record: Dict) -> Dict:
    pid = record.get('patient_id') or record.get('id') or '<unknown>'
    bp_raw = record.get('blood_pressure')
    temp_raw = record.get('temperature')
    age_raw = record.get('age')

    systolic, diastolic = parse_blood_pressure(bp_raw)
    bp_score = score_bp(systolic, diastolic)

    temp = parse_temperature(temp_raw)
    temp_score = score_temperature(temp)

    age = parse_age(age_raw)
    age_score = score_age(age)

    total = bp_score + temp_score + age_score

    data_issues = []
    if systolic is None or diastolic is None:
        data_issues.append('bp')
    if temp is None:
        data_issues.append('temp')
    if age is None:
        data_issues.append('age')

    return {
        'patient_id': pid,
        'systolic': systolic,
        'diastolic': diastolic,
        'bp_score': bp_score,
        'temperature': temp,
        'temp_score': temp_score,
        'age': age,
        'age_score': age_score,
        'total_risk': total,
        'data_issues': data_issues,
    }


def fetch_all_patients(api_key: str, limit: int = 5) -> List[Dict]:
    headers = {'x-api-key': api_key}
    page = 1
    all_patients = []
    while True:
        url = f"{BASE_URL}/api/patients"
        params = {'page': page, 'limit': limit}
        r = request_with_retries('GET', url, headers=headers, params=params)
        data = r.json()
        page_data = data.get('data', [])
        all_patients.extend(page_data)
        pagination = data.get('pagination', {})
        if not pagination:
            break
        if not pagination.get('hasNext'):
            break
        page += 1
    return all_patients


def analyze_patients(records: List[Dict]) -> Dict[str, List[str]]:
    high_risk = []
    fever = []
    data_quality = []

    for rec in records:
        res = process_patient(rec)
        pid = res['patient_id']
        if res['total_risk'] >= 4:
            high_risk.append(pid)
        if res['temperature'] is not None and res['temperature'] >= 99.6:
            fever.append(pid)
        if res['data_issues']:
            data_quality.append(pid)

    # deduplicate
    return {
        'high_risk_patients': sorted(set(high_risk)),
        'fever_patients': sorted(set(fever)),
        'data_quality_issues': sorted(set(data_quality)),
    }


def submit_results(api_key: str, payload: Dict) -> Dict:
    headers = {'x-api-key': api_key, 'Content-Type': 'application/json'}
    url = f"{BASE_URL}/api/submit-assessment"
    r = request_with_retries('POST', url, headers=headers, json_data=payload)
    return r.json()

# --- CLI ---

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--api-key', default=DEFAULT_API_KEY, help='API key for the assessment')
    parser.add_argument('--limit', type=int, default=5, help='page limit (max 20)')
    parser.add_argument('--submit', action='store_true', help='Submit results to the assessment API')
    args = parser.parse_args()

    print('\n🔧 Fetching patient data...')
    patients = fetch_all_patients(args.api_key, limit=args.limit)
    print(f'Fetched {len(patients)} patients')

    print('\n🧠 Analyzing records and computing risk scores...')
    results = analyze_patients(patients)

    # print('\n✅ Results:')
    # print(json.dumps(results, indent=2))

    if args.submit:
        print('\n📤 Submitting assessment...')
        resp = submit_results(args.api_key, results)
        print('\n📌 Submission response:')
        print(json.dumps(resp, indent=2))
    else:
        print('\n💡 Not submitting; use --submit to send results (3 attempts available).')

if __name__ == '__main__':
    main()
