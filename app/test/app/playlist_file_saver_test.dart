import 'package:encore/app/playlist_file_saver.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const channel = MethodChannel('app.encore/share');
  final messenger =
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;

  tearDown(() => messenger.setMockMethodCallHandler(channel, null));

  test('it asks Android to save the named playlist file and its contents',
      () async {
    MethodCall? asked;
    messenger.setMockMethodCallHandler(channel, (call) async {
      asked = call;
      return true;
    });

    final saved = await const PlaylistFileSaver().save(
      name: 'Road trip.csv',
      mime: 'text/csv',
      content: 'title,artist,album,length\r\n',
    );

    expect(saved, isTrue);
    expect(asked?.method, 'saveFile');
    expect(asked?.arguments, {
      'name': 'Road trip.csv',
      'mime': 'text/csv',
      'content': 'title,artist,album,length\r\n',
    });
  });
}
