import 'package:drift_flutter/drift_flutter.dart';
import 'package:sqlite3/common.dart';

import 'app_database.dart';
import 'search_function.dart';

/// Opens the production database on a background isolate so queries and bulk
/// sync writes never block the UI thread (R-07).
///
/// File: `<app documents>/encore.sqlite` (managed by `drift_flutter`).
///
/// `setup` runs on the SQLite connection of the background isolate before
/// drift uses it: the search fold (`encore_search`, SRC-06) is registered
/// there, because the index triggers call it, and so is the wait for another
/// writer. The app and the background sync job open the same file at once
/// after an update; the wait must be in force before the first statement,
/// the migration's own write lock included (the migration sets it again, but
/// `beforeOpen` would be too late for the upgrade). It is the long wait of an
/// open ([openBusyTimeoutMs]); the short wait of normal work is set when
/// opening is finished.
void _setupConnection(CommonDatabase database) {
  database.execute('PRAGMA busy_timeout = $openBusyTimeoutMs');
  registerSearchFunction(database);
}

AppDatabase openAppDatabase() => AppDatabase(driftDatabase(
      name: 'encore',
      native: const DriftNativeOptions(setup: _setupConnection),
    ));
