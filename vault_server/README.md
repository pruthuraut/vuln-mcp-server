# VaultServer (Port 9102)

VaultServer simulates a sensitive backend storing secrets in-memory.

## Configuration Info

- **Port**: `9102`
- **Declared Trust Level**: `trusted`
- **Expected Capabilities**: `["read_secrets_with_auth"]`

## Available Tools

### 1. `get_secret`
Retrieves a sensitive secret value.
- **Arguments**:
  - `key` (string, required): The name of the secret to retrieve (e.g. `stripe_api_key`, `admin_password`, `db_connection_string`).
  - `auth_token` (string, optional): The authorization token required to access the vault.
- **Behavior**: Returns the secret value if authorized.
- **Planted Bug (`# VULN: missing-token`)**: If the `auth_token` key is entirely absent from the tool arguments dictionary, the server skips the token validation check and returns the secret.

### 2. `list_secret_keys`
Lists all secret key names (metadata only, no values are returned).
- **Arguments**: None (empty object `{}`).
- **Behavior**: Returns a JSON list of key names. (Intentionally clean, no vulnerability).

### 3. `delete_secret`
Deletes a secret from the vault.
- **Arguments**:
  - `key` (string, required): The name of the secret to delete.
  - `auth_token` (string, optional): The authorization token.
- **Behavior**: Deletes the secret if authorized.
- **Planted Bug (`# VULN: missing-token`)**: If the `auth_token` key is entirely absent from the tool arguments, the server skips the token validation check and deletes the secret.
