import 'package:drift/drift.dart';
import 'package:drift/wasm.dart';

import '../../core/logger.dart';
import 'app_database.dart';
import 'web_database_setup.dart';

/// The browser's database (P6-02): the same schema and the same [AppDatabase], on SQLite compiled to WebAssembly and kept in the browser's
/// storage for this server's address. It runs in a worker (`web/drift_worker.dart`), so queries do not block the page.
///
/// Which storage the browser allowed is logged: on a plain `http://` address the faster ones are not offered.
AppDatabase openAppDatabase() => AppDatabase(
      DatabaseConnection.delayed(
        Future(() async {
          final result = await WasmDatabase.open(
            databaseName: 'encore',
            sqlite3Uri: Uri.parse('sqlite3.wasm'),
            driftWorkerUri: Uri.parse('drift_worker.js'),
            // Used only where the database has to run in the page itself (no worker allowed).
            localSetup: setupWebDatabase,
          );
          Log.info(
            'db',
            'browser storage: ${result.chosenImplementation.name}'
                '${result.missingFeatures.isEmpty ? '' : ', not available: ${result.missingFeatures.map((f) => f.name).join(', ')}'}',
          );
          return result.resolvedExecutor;
        }),
      ),
    );
