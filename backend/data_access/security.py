import os
import hashlib
import hmac

def hash_pw(password):
    salt = os.urandom(16)
    return salt.hex() + "$" + hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt, 100_000
    ).hex()

def check_pw(password, hashed):
    salt, expected = hashed.split("$")
    actual = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 100_000
    ).hex()
    return hmac.compare_digest(actual, expected)
