from getpass import getpass
from service_desk.operator_auth import password_hash
from service_desk.operator_credentials import minimum, validate

if __name__ == '__main__':
    password = getpass(f'Operator password (minimum {minimum()} characters): ')
    try:
        validate(password)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    if password != getpass('Repeat password: '):
        raise SystemExit('Password too short or mismatch')
    print(password_hash(password))
