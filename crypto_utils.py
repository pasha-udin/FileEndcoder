
import os
import base64

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


MAGIC = b"FENC1"


def generate_key(password, salt):
    kdf = Scrypt(
        salt=salt,
        length=32,
        n=2**14,
        r=8,
        p=1
    )

    key = kdf.derive(password.encode("utf-8"))
    return base64.urlsafe_b64encode(key)


def encrypt_file(file_path, password):
    if not password:
        raise ValueError("Введите пароль")

    with open(file_path, "rb") as file:
        data = file.read()

    salt = os.urandom(16)
    key = generate_key(password, salt)

    encrypted_data = Fernet(key).encrypt(data)

    output_path = file_path + ".enc"

    with open(output_path, "xb") as file:
        file.write(MAGIC + salt + encrypted_data)

    return output_path


def decrypt_file(file_path, password):
    if not password:
        raise ValueError("Введите пароль")

    with open(file_path, "rb") as file:
        data = file.read()

    if not data.startswith(MAGIC) or len(data) < 21:
        raise ValueError("Неверный формат файла")

    salt = data[5:21]
    encrypted_data = data[21:]

    key = generate_key(password, salt)

    try:
        decrypted_data = Fernet(key).decrypt(encrypted_data)
    except InvalidToken:
        raise ValueError("Неверный пароль или повреждённый файл")

    if not file_path.endswith(".enc"):
        raise ValueError("Неверное расширение файла")

    output_path = file_path[:-4]

    with open(output_path, "xb") as file:
        file.write(decrypted_data)

    return output_path
