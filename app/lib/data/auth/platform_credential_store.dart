import 'credential_store.dart';

/// Where this platform keeps the sign-in: the phone's Keystore. The browser's answer is in `platform_credential_store_web.dart`.
CredentialStore platformCredentialStore() => SecureCredentialStore();

/// A phone's sign-in does not end with a tab.
TabSignIn? platformTabSignIn() => null;
