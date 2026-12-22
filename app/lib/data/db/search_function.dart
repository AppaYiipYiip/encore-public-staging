import 'package:sqlite3/common.dart';

import '../../domain/search_text.dart';

/// Registers `encore_search(text)`: the folded words the offline index stores
/// for a title, artist or album ([searchIndexText]).
///
/// The index triggers call it, so every writer of the rows feeds the index
/// without knowing it: a new writer cannot forget the fold, and the query side
/// ([searchMatch], in `search_dao.dart`) reads the same rule.
void registerSearchFunction(CommonDatabase database) {
  database.createFunction(
    functionName: 'encore_search',
    argumentCount: const AllowedArgumentCount(1),
    deterministic: true,
    // The triggers of the index call it, and SQLite refuses a DIRECTONLY
    // function there. It is safe to lift: the fold reads nothing but its
    // argument and has no side effect.
    directOnly: false,
    function: (args) {
      final value = args.first;
      return value is String ? searchIndexText(value) : null;
    },
  );
}
