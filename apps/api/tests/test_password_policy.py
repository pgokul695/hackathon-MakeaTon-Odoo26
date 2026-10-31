"""
Tests for password policy validation rules and boundary conditions.
Policy:
- Strictly MORE than 8 characters (min 9)
- Maximum 128 characters
- At least 1 uppercase letter [A-Z]
- At least 1 lowercase letter [a-z]
- At least 1 special character
- Returns structured list of every unmet rule
"""

from app.core.security import validate_password_policy


def test_password_policy_boundary_8_vs_9_characters():
    # Exactly 8 characters (must be rejected)
    unmet_8 = validate_password_policy("Abc!1234")
    assert len(unmet_8) == 1
    assert "at least 9 characters" in unmet_8[0].lower()

    # Exactly 9 characters (valid if other rules met)
    unmet_9 = validate_password_policy("Abc!12345")
    assert unmet_9 == []


def test_password_policy_all_unmet_rules_returned():
    # Empty string violates min length, uppercase, lowercase, special char
    unmet = validate_password_policy("")
    assert len(unmet) == 4
    assert any("at least 9 characters" in r for r in unmet)
    assert any("uppercase" in r for r in unmet)
    assert any("lowercase" in r for r in unmet)
    assert any("special character" in r for r in unmet)


def test_password_policy_missing_uppercase():
    unmet = validate_password_policy("password!123")
    assert len(unmet) == 1
    assert "uppercase" in unmet[0]


def test_password_policy_missing_lowercase():
    unmet = validate_password_policy("PASSWORD!123")
    assert len(unmet) == 1
    assert "lowercase" in unmet[0]


def test_password_policy_missing_special_character():
    unmet = validate_password_policy("Password123")
    assert len(unmet) == 1
    assert "special character" in unmet[0]


def test_password_policy_maximum_length_128():
    # Exactly 128 characters
    valid_128 = "A" + "a" * 125 + "!1"
    assert len(valid_128) == 128
    assert validate_password_policy(valid_128) == []

    # 129 characters (violates maximum)
    invalid_129 = valid_128 + "x"
    assert len(invalid_129) == 129
    unmet = validate_password_policy(invalid_129)
    assert any("128 characters" in r for r in unmet)
