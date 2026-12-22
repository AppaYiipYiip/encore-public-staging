import 'package:drift/drift.dart';

import 'app_database.dart';

/// The profile in use: of the people who signed in on this device, the one
/// chosen last (signing in or switching stamps `lastUsedAtMs`); the first when
/// none was ever chosen.
///
/// One rule, in one place, for everything that has to know which account it is
/// acting for: the app's session and the background pass, which runs with no
/// providers at all (docs/34 CF-38, G-5: deliver for the profile that is
/// active).
SimpleSelectStatement<$ServersTable, ServerRow> profileInUse(AppDatabase db) =>
    db.select(db.servers)
      ..orderBy([
        (s) => OrderingTerm.desc(s.lastUsedAtMs),
        (s) => OrderingTerm.asc(s.id),
      ])
      ..limit(1);
