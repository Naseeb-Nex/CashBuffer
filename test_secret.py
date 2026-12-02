import secrets
import string
secret = ''.join(secrets.choice(string.ascii_letters + string.digits + "!@#$%^&*()") for _ in range(35))
print(secret)
