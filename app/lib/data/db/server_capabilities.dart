import 'dart:convert';

import 'app_database.dart';

/// The capabilities saved with a server profile (what a "Test & continue" and later looks learned about it).
Map<String, dynamic> serverCapabilities(ServerRow server) {
  try {
    final decoded = jsonDecode(server.capabilitiesJson);
    return decoded is Map ? decoded.cast<String, dynamic>() : const {};
  } on FormatException {
    return const {};
  }
}

/// Whether the profile is an Encore one NOW, read from the database. Whatever was made while it was still a plain music server's (a session
/// about to be replaced, the background job) does not hear of the change, and must not write the old way again: it would put old rows back
/// beside the refs, retire every ref, or deliver an edit to the music server behind the Encore server's back (B-140).
Future<bool> profileIsEncoreNow(AppDatabase db, int serverId) async {
  final row = await (db.select(db.servers)..where((s) => s.id.equals(serverId)))
      .getSingleOrNull();
  return row != null && serverCapabilities(row)['encore'] == true;
}
