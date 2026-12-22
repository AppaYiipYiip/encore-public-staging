import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/search_dao.dart';
import 'package:flutter_test/flutter_test.dart';

/// SRC-06, the whole alphabet table: a title written the way a library has it,
/// what a person types, and whether the song must be found.
///
/// Every row is one writing system (or one of its traps: marks, half width,
/// final sigma, dotted i, a decomposed form). A row that must NOT be found is
/// there on purpose: it is a limit written down, not hidden (see the reason).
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

  Future<String> add(String title) async {
    const id = 't1';
    await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: id,
          title: title,
          artist: const Value('Artist'),
        ));
    return id;
  }

  Future<List<String>> found(String typed) async =>
      [for (final t in await SearchDao(db).tracks(serverId, typed).get()) t.id];

  const rows = <({String id, String title, String typed, bool finds})>[
    // Arabic, with every form a person may type or a tag may hold.
    (id: 'ar-harakat', title: 'مَرْحَبًا بالعالم', typed: 'مرحبا', finds: true),
    (id: 'ar-alef', title: 'أحمد آخر', typed: 'احمد اخر', finds: true),
    (id: 'ar-taa', title: 'مكتبة', typed: 'مكتبه', finds: true),
    (id: 'ar-maqsura', title: 'مصطفى', typed: 'مصطفي', finds: true),
    (id: 'ar-digits', title: 'رقم ١٢٣', typed: '123', finds: true),
    (id: 'ar-digits-back', title: 'رقم 123', typed: '١٢٣', finds: true),
    // Persian (Farsi yeh and kaf) and Urdu (retroflex letters).
    (id: 'fa-yeh', title: 'فیروز', typed: 'فيروز', finds: true),
    (id: 'ur-letters', title: 'ٹھیک ہے', typed: 'ٹھیک', finds: true),
    // Hebrew, with and without the points.
    (id: 'he-niqqud', title: 'שָׁלוֹם עולם', typed: 'שלום', finds: true),
    (id: 'he-plain', title: 'שלום עולם', typed: 'עולם', finds: true),
    // Indic scripts: vowel signs are marks inside the word, not gaps.
    (id: 'hi-word', title: 'संगीत की दुनिया', typed: 'संगीत', finds: true),
    (id: 'hi-not', title: 'सागर तट', typed: 'संगीत', finds: false),
    (id: 'bn-word', title: 'আমার সোনার বাংলা', typed: 'সোনার', finds: true),
    (id: 'ta-word', title: 'தமிழ் பாடல்', typed: 'தமிழ்', finds: true),
    // Thai, Lao, Khmer, Burmese: written without spaces between words.
    (id: 'th-inside', title: 'เพลงรัก ของเรา', typed: 'รัก', finds: true),
    (id: 'lo-inside', title: 'ສະບາຍດີ ລາວ', typed: 'ບາຍ', finds: true),
    (id: 'km-inside', title: 'ភ្លេងខ្មែរ', typed: 'ខ្មែរ', finds: true),
    (id: 'my-inside', title: 'မြန်မာသီချင်း', typed: 'သီချင်း', finds: true),
    // Japanese: hiragana, katakana (full and half width), kanji.
    (id: 'ja-hira-inside', title: '夜に駆ける', typed: 'ける', finds: true),
    (id: 'ja-kata-full', title: 'カタカナ', typed: 'タカナ', finds: true),
    (id: 'ja-kata-half', title: 'ｶﾀｶﾅ', typed: 'タカナ', finds: true),
    (id: 'ja-kanji', title: '東京物語', typed: '京物', finds: true),
    // Chinese, simplified and traditional AS TYPED (the fold does not convert
    // one to the other: that is an alias, not a fold).
    (id: 'zh-simplified', title: '我的中国心', typed: '中国', finds: true),
    (id: 'zh-traditional', title: '我的中國心', typed: '中國', finds: true),
    (id: 'zh-cross', title: '我的中國心', typed: '中国', finds: false),
    // Korean: words are written with spaces, so a word is found from its
    // start; a syllable in the middle of a word is not (said plainly).
    (id: 'ko-prefix', title: '사랑해', typed: '사랑', finds: true),
    (id: 'ko-middle', title: '사랑해', typed: '랑해', finds: false),
    // Cyrillic: ё/е, stress accent.
    (id: 'ru-yo', title: 'Мой ёжик', typed: 'ежик', finds: true),
    (id: 'ru-yo-back', title: 'ежик', typed: 'ёжик', finds: true),
    (id: 'ru-stress', title: 'мой дру́г', typed: 'друг', finds: true),
    (id: 'uk-prefix', title: 'Привіт', typed: 'прив', finds: true),
    // Greek: accents and the final sigma.
    (id: 'el-accent', title: 'Καλημέρα', typed: 'καλημερα', finds: true),
    (id: 'el-sigma', title: 'Οδυσσεύς', typed: 'οδυσσευς', finds: true),
    // Turkish: dotted and dotless i.
    (id: 'tr-dotless', title: 'Işık', typed: 'isik', finds: true),
    (id: 'tr-dotted', title: 'İstanbul', typed: 'istanbul', finds: true),
    // Vietnamese, Polish, German, Danish, French, Spanish.
    (id: 'vi-tones', title: 'Tiếng Việt', typed: 'tieng viet', finds: true),
    (id: 'pl-lstroke', title: 'Łukasz', typed: 'lukasz', finds: true),
    (id: 'de-sharps', title: 'Straße', typed: 'strasse', finds: true),
    (id: 'da-slash-o', title: 'Bjørn', typed: 'bjorn', finds: true),
    (id: 'fr-acute', title: 'Édith Piaf', typed: 'edith', finds: true),
    (id: 'es-acute', title: 'Corazón', typed: 'corazon', finds: true),
    // Full width Latin, and both forms of the same text.
    (id: 'fullwidth', title: 'ＡＢＣ', typed: 'abc', finds: true),
    (id: 'decomposed', title: 'Beyonce\u0301', typed: 'Beyoncé', finds: true),
    (id: 'precomposed', title: 'Beyoncé', typed: 'Beyonce\u0301', finds: true),
    // Emoji and punctuation inside titles.
    (id: 'emoji', title: '🎵 AC/DC 🎵', typed: 'ac/dc', finds: true),
    (id: 'bang', title: 'P!nk', typed: 'p!nk', finds: true),
    // Written down, not hidden: a word joined by punctuation is two words to
    // the fold, so typing it without the punctuation misses (the owner tunes
    // this against Spotify later; it is a matching rule, not a ranking one).
    (id: 'bang-gap', title: 'P!nk', typed: 'pink', finds: false),
    (id: 'slash-gap', title: 'AC/DC', typed: 'acdc', finds: false),
    (
      id: 'apostrophe-gap',
      title: "Don't Stop",
      typed: 'dont stop',
      finds: false
    ),
    (id: 'dollar', title: r'$uicideboy$', typed: r'$uicideboy$', finds: true),
  ];

  for (final row in rows) {
    test('${row.id}: ${row.finds ? 'is found' : 'is not found'}', () async {
      final id = await add(row.title);
      final hits = await found(row.typed);
      expect(hits, row.finds ? [id] : isEmpty);
    });
  }
}
