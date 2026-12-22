import 'package:drift_flutter/drift_flutter.dart';

import 'app_database.dart';
import 'search_function.dart';

/// Opens the production database on a background isolate so queries and bulk
/// sync writes never block the UI thread (R-07).
///
/// File: `<app documents>/encore.sqlite` (managed by `drift_flutter`).
///
/// `setup` registers the search fold on the SQLite connection of the
/// background isolate (`encore_search`, SRC-06): the index triggers call it,
/// so it must be there before any row is written.
AppDatabase openAppDatabase() => AppDatabase(driftDatabase(
      name: 'encore',
      native: const DriftNativeOptions(setup: registerSearchFunction),
    ));
