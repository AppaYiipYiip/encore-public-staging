import 'package:encore/app/server_kind.dart';
import 'package:encore/data/repos/downloads_repository.dart' show FailedSong;
import 'package:encore/domain/download_line.dart' show kDownloadCutReason;
import 'package:encore/features/settings/diagnostics_screen.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('report has titled sections, then the log', () {
    final text = buildDiagnosticsReport(
      sections: {
        'App': 'Encore 0.1.0 (profile)',
        'Server': 'tracks: 5049',
      },
      log: ['line one', 'line two'],
    );
    expect(text, contains('== App =='));
    expect(text, contains('Encore 0.1.0 (profile)'));
    expect(
        text.indexOf('== Server =='), greaterThan(text.indexOf('== App ==')));
    expect(text.indexOf('== Recent log =='),
        greaterThan(text.indexOf('== Server ==')));
    expect(text, endsWith('line two\n'));
  });

  group('F53: which kind of server the session is talking to', () {
    test('an Encore server is said so', () {
      expect(describeSessionMode(signedIn: true, kind: ServerKind.encore),
          'Encore server');
    });

    test(
        'a plain music server that is still being looked at says it is still looking',
        () {
      expect(describeSessionMode(signedIn: true, kind: ServerKind.detecting),
          'plain music server, still looking for an Encore server');
    });

    test('a plain music server that answered as one is only plain', () {
      expect(describeSessionMode(signedIn: true, kind: ServerKind.plain),
          'plain music server');
    });

    test('nobody signed in has no session to describe', () {
      expect(describeSessionMode(signedIn: false, kind: ServerKind.plain),
          'none (nobody is signed in, or it is still starting)');
    });
  });

  test('an empty log still yields a valid report', () {
    final text = buildDiagnosticsReport(sections: {}, log: []);
    expect(text.trim(), '== Recent log ==');
  });

  test('failed downloads are named with a plain sentence, never the raw reason',
      () {
    final text = describeFailedDownloads(const [
      FailedSong(
          ref: 'sr_1', title: 'Nude', artist: '', error: kDownloadCutReason),
      FailedSong(
          ref: 'sr_2',
          title: 'Airbag',
          artist: '',
          error: 'TaskHttpException: HTTP 502 from the music server'),
    ]);

    expect(text, startsWith('could not be downloaded: 2'));
    expect(text, contains('Nude: Your server sent only part of this song.'));
    expect(text, contains('Airbag: Could not be saved on this phone.'));
    expect(text, isNot(contains('cut off')));
    expect(text, isNot(contains('TaskHttpException')));
    expect(text, isNot(contains('502')));
  });

  test('a long list of failures is counted after twenty, as the server names',
      () {
    final text = describeFailedDownloads([
      for (var i = 0; i < 25; i++)
        FailedSong(ref: 'sr_$i', title: 'Song $i', artist: '', error: 'x')
    ]);

    expect(text, startsWith('could not be downloaded: 25'));
    expect(text, contains('Song 19:'));
    expect(text, isNot(contains('Song 20:')));
    expect(text, contains('and 5 more'));
  });
}
