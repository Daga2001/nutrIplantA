"""Registration input contracts from SCRUM-16."""
import pytest
from pydantic import ValidationError

from auth.api.dtos.register_dto import RegisterRequest


def test_eight_character_password_and_optional_email_are_accepted():
    data = RegisterRequest(
        username="Carlos", full_name="Carlos Ramírez", email="",
        password="Abcdef1!", confirm_password="Abcdef1!",
        role="AGRICULTOR", policy_accepted=True,
    )
    assert data.email is None
    assert data.username == "Carlos"


@pytest.mark.parametrize("changes", [
    {"username":"con espacio"}, {"username":"josé"}, {"username":"abc"},
    {"username":"a"*21}, {"full_name":"ab"}, {"full_name":"a"*101},
    {"email":"bad@email"}, {"password":"Abcdef1"}, {"password":"A"*65},
    {"confirm_password":"different"}, {"role":"ADMIN"}, {"policy_accepted":False},
])
def test_invalid_registration_is_rejected(changes):
    payload = {"username": "Carlos", "full_name": "Carlos Ramírez", "email": None,
               "password": "Abcdef1!", "confirm_password": "Abcdef1!",
               "role": "AGRICULTOR", "policy_accepted": True}
    with pytest.raises(ValidationError):
        RegisterRequest(**(payload | changes))
