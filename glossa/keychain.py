"""The Gemini API key lives in the macOS Keychain, never in a file."""
import Security

SERVICE = "io.github.ugenyng.glossa"
ACCOUNT = "gemini-api-key"


def _query(service):
    return {
        Security.kSecClass: Security.kSecClassGenericPassword,
        Security.kSecAttrService: service,
        Security.kSecAttrAccount: ACCOUNT,
    }


def get_key(service=SERVICE):
    query = {**_query(service), Security.kSecReturnData: True, Security.kSecMatchLimit: Security.kSecMatchLimitOne}
    status, data = Security.SecItemCopyMatching(query, None)
    return bytes(data).decode("utf-8") if status == 0 and data is not None else ""


def set_key(key, service=SERVICE):
    data = {Security.kSecValueData: key.encode("utf-8")}
    status = Security.SecItemUpdate(_query(service), data)
    if status == Security.errSecItemNotFound:
        item = {**_query(service), **data, Security.kSecAttrLabel: "Glossa: Gemini API key"}
        status = Security.SecItemAdd(item, None)[0]
    if status != 0:
        raise OSError(f"Keychain error {status}")


def delete_key(service=SERVICE):
    Security.SecItemDelete(_query(service))
