from getpass import getpass
from service_desk.operator_auth import password_hash

if __name__ == '__main__':
    password = getpass('Operator password (minimum 12 characters): ')
    if len(password) < 12 or password != getpass('Repeat password: '):
        raise SystemExit('Password too short or mismatch')
    print(password_hash(password))
