import 'package:sqlite3/common.dart';

import 'search_function.dart';

/// What every connection of the browser's database gets before drift uses it, in the worker and in the page alike: the search fold the
/// index triggers call. (No `busy_timeout`: one worker is the only writer.)
void setupWebDatabase(CommonDatabase database) =>
    registerSearchFunction(database);
