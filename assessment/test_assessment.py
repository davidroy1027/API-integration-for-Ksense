from run_assessment import parse_blood_pressure, score_bp, parse_temperature, score_temperature, parse_age, score_age


def test_bp_parsing_and_scoring():
    assert parse_blood_pressure('120/80') == (120, 80)
    assert parse_blood_pressure('150/') == (None, None)
    assert score_bp(119, 79) == 1
    assert score_bp(125, 75) == 2
    assert score_bp(135, 85) == 3
    assert score_bp(150, 95) == 4


def test_temp_parsing_and_scoring():
    assert parse_temperature('98.6') == 98.6
    assert parse_temperature('TEMP_ERROR') is None
    assert score_temperature(98.6) == 0
    assert score_temperature(99.7) == 1
    assert score_temperature(101.0) == 2


def test_age_parsing_and_scoring():
    assert parse_age('39') == 39
    assert parse_age('sixty') is None
    assert score_age(30) == 1
    assert score_age(50) == 1
    assert score_age(70) == 2
