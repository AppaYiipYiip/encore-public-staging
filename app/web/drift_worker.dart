// The database's worker (P6-02), compiled to web/drift_worker.js by the web build (never committed):
//   dart compile js -O4 -o web/drift_worker.js web/drift_worker.dart
import 'package:drift/wasm.dart';
import 'package:encore/data/db/web_database_setup.dart';

void main() =>
    WasmDatabase.workerMainForOpen(setupAllDatabases: setupWebDatabase);
