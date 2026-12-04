import '../../app/providers.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_writer.dart';
import 'jam_songs.dart';

/// The library row of a Jam's song, which is what everything that acts on a song needs (playing it, liking it, its menu): the row the phone
/// has, else the song is asked of the server and given one. A row that was retired is asked for again (liked as it is, it would still be
/// missing from every list). An id the server has since merged into another answers as the one that stayed, and so does this. `null`: the
/// server did not give the song.
Future<TrackRow?> jamSongRow(Reader read, String ref) async {
  final here = await read(libraryRepositoryProvider)?.trackOnce(ref);
  if (here != null && here.deletedAtMs == null) return here;
  final session = await read(sessionProvider.future);
  final api = session?.encoreApi;
  if (session == null || api == null) return null;
  final found = (await api.ref(ref)).valueOrNull;
  if (found == null) return null;
  await EncoreWriter(read(databaseProvider), session.server.id,
          ownerName: session.server.username)
      .upsertRefs([found]);
  return read(libraryRepositoryProvider)?.trackOnce(found.id);
}
