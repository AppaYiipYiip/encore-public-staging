import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/search_dao.dart';
import 'package:flutter_test/flutter_test.dart';

/// Audit B-84 (6 Nov 2026): what the phone's own search (the one Search offline, P1-16, shows its results from) did not find outside the
/// Latin alphabet. It was written down as skipped tests; SRC-06 fixed it, so they run. The index now stores the fold's words
/// (`app_database.dart`, `search_function.dart`) and the query asks for the same ones (`searchMatch`, `domain/search_text.dart`), with
/// marks kept inside a word and scripts written without spaces cut into findable units.
///
/// Each test is what a person does: types a word of a title written in their script and expects that song, and no other.
///
/// Each test is what a person does: types a word of a title written in their script and expects that song, and no other.
void main() {
  late AppDatabase db;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home server',
          username: 'marwa',
          endpointsJson: '[]',
          createdAtMs: 0,
        ));
  });
  tearDown(() => db.close());

  Future<void> add(String id, String title) =>
      db.into(db.tracks).insert(TracksCompanion.insert(
            serverId: serverId,
            id: id,
            title: title,
            artist: const Value('Artist'),
          ));

  Future<List<String>> found(String typed) async =>
      [for (final t in await SearchDao(db).tracks(serverId, typed).get()) t.id];

  test('Hindi: a whole word is found, and only the songs that have it',
      () async {
    await add('hi-1', 'संगीत की दुनिया');
    // The second song must not answer: before SRC-06 both titles were cut at
    // their vowel signs into single letters, so संगीत matched सागर तट.
    await add('hi-2', 'सागर तट');

    expect(await found('संगीत'), ['hi-1']);
  });

  test('Thai: a word inside a title is found', () async {
    await add('th-1', 'เพลงรัก ของเรา');

    expect(await found('รัก'), ['th-1']);
  });

  test('Japanese: a word inside a title is found', () async {
    await add('ja-1', '夜に駆ける');

    expect(await found('駆ける'), ['ja-1']);
  });

  test('Chinese: a word inside a title is found', () async {
    await add('zh-1', '我的中国心');

    expect(await found('中国'), ['zh-1']);
  });

  test(
      'Arabic: a word typed without the vowel marks finds the title written with them',
      () async {
    await add('ar-1', 'مَرْحَبًا بالعالم');

    expect(await found('مرحبا'), ['ar-1']);
  });

  test('Arabic: every alef and hamza form is one letter', () async {
    await add('ar-alef', 'أحمد آخر');
    await add('ar-other', 'محمود');
    await add('ar-other-2', 'بيت');

    expect(await found('احمد اخر'), ['ar-alef']);
    expect(await found('أحمد'), ['ar-alef']);
  });

  test('Arabic: taa marbuta meets haa', () async {
    await add('ar-taa', 'مكتبة');
    await add('ar-other', 'محمود');

    expect(await found('مكتبه'), ['ar-taa']);
    expect(await found('مكتبة'), ['ar-taa']);
  });

  test('Arabic: alef maqsura meets yaa', () async {
    await add('ar-maqsura', 'مصطفى');
    await add('ar-other', 'محمود');

    expect(await found('مصطفي'), ['ar-maqsura']);
    expect(await found('مصطفى'), ['ar-maqsura']);
  });

  test('Arabic: Arabic-Indic digits are typed as ASCII digits', () async {
    await add('ar-digits', 'رقم ١٢٣');
    await add('ar-other', 'محمود');

    expect(await found('123'), ['ar-digits']);
    expect(await found('رقم ١٢٣'), ['ar-digits']);
  });
}
