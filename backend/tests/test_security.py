from app.security import hash_password, verify_password


def test_password_hash_is_salted_and_verifiable():
    password = "correct horse battery staple"
    first = hash_password(password)
    second = hash_password(password)

    assert first.startswith("scrypt$")
    assert first != second
    assert verify_password(password, first)
    assert not verify_password("incorrect password", first)


def test_unknown_password_hash_format_is_rejected():
    assert not verify_password("any password", "not-a-supported-hash")
