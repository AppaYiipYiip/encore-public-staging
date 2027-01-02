import '../db/app_database.dart';
import 'credential_store.dart';
import 'join_handoff_stub.dart'
    if (dart.library.js_interop) 'join_handoff_web.dart';

/// After the invitation page makes an account, this tab may hold the new device.
/// A phone has nothing to take: the app itself made the account.
Future<void> takeJoinHandoff(AppDatabase db, CredentialStore store) =>
    takeJoinHandoffImpl(db, store);
