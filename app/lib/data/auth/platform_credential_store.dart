import 'credential_store.dart';

/// Where this platform keeps the sign-in: the phone's Keystore. The browser's answer is in `platform_credential_store_web.dart`.
CredentialStore platformCredentialStore() => SecureCredentialStore();
