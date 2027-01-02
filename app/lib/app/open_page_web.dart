import 'package:web/web.dart' as web;

/// In a browser: a new tab, which learns nothing of this one.
Future<bool> openPage(Uri url) async {
  web.window.open('$url', '_blank', 'noopener');
  return true;
}
