import '../../app/providers.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_writer.dart';
import 'jam_songs.dart';

/// The library row of a Jam's song, which is what everything that acts on a song needs (playing it, liking it, its menu): the row the phone
/// has, else the song is asked of the server and given one. A row that was retired is asked for again (liked as it is, it would still be
/// missing from every list). An id the server has since merged into another answers as the one that stayed, and so does this. `null`: the
/// server did not give the song.
Future<TrackRow?> jamSongRow(Reader read, String ref) async {
  final library = read(libraryRepositoryProvider);
  final here = await library?.trackOnce(ref);
  if (here != null && here.deletedAtMs == null) return here;
  // The rest needs the session and the database: read both now, before the
  // next await. The screen that pressed can be gone by the time the server
  // answers, and a widget's ref goes with it, but the save must still finish.
  final sessionFuture = read(sessionProvider.future);
  final database = read(databaseProvider);
  final session = await sessionFuture;
  final api = session?.encoreApi;
  if (session == null || api == null) return null;
  final found = (await api.ref(ref)).valueOrNull;
  if (found == null) return null;
  await EncoreWriter(database, session.server.id,
          ownerName: session.server.username)
      .upsertRefs([found]);
  return library?.trackOnce(found.id);
}
