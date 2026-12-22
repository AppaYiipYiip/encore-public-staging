import 'package:encore/core/server_url.dart';
import 'package:encore/data/auth/server_setup_service.dart';
import 'package:encore/data/sync/endpoint_resolver.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('canonicalBaseUrl', () {
    test('has no query or fragment marks at all', () {
      final url = canonicalBaseUrl(Uri.parse('http://192.168.50.129:4533?#'));
      expect(url.toString(), 'http://192.168.50.129:4533');
    });

    test('drops trailing slashes but keeps a sub-path', () {
      expect(
          canonicalBaseUrl(Uri.parse('https://nas.example.org/navidrome///'))
              .toString(),
          'https://nas.example.org/navidrome');
    });

    test('keeps credentials-free host and explicit port', () {
      expect(canonicalBaseUrl(Uri.parse('http://music.lan:8080/')).toString(),
          'http://music.lan:8080');
    });

    test('string concatenation with a REST path stays a real path', () {
      final base = canonicalBaseUrl(Uri.parse('http://host:4533?#'));
      final url = Uri.parse('$base/rest/stream?id=1');
      expect(url.path, '/rest/stream');
      expect(url.queryParameters['id'], '1');
      expect(url.fragment, isEmpty);
    });
  });

  group('what the user types', () {
    test('normalizeUrl produces a clean base', () {
      expect(ServerSetupService.normalizeUrl('192.168.1.5:4533')!.toString(),
          'http://192.168.1.5:4533');
      expect(
          ServerSetupService.normalizeUrl(' http://nas.local/navidrome/ ')!
              .toString(),
          'http://nas.local/navidrome');
    });

    test('every shape a real address has is kept', () {
      const accepted = <String, String>{
        '192.168.1.5:4533': 'http://192.168.1.5:4533',
        'http://nas:4533': 'http://nas:4533',
        'https://music.example.org/encore': 'https://music.example.org/encore',
        '[fd00::1]:4533': 'http://[fd00::1]:4533',
        'http://[fd00::1]': 'http://[fd00::1]',
        // A link-local address carries the interface it is reached on.
        '[fe80::1%eth0]': 'http://[fe80::1%25eth0]',
        '[fe80::1%25eth0]:4533': 'http://[fe80::1%25eth0]:4533',
        // Docker names its services with underscores.
        'host_with_underscore': 'http://host_with_underscore',
        'my-nas.local': 'http://my-nas.local',
        // A name in its ASCII form.
        'xn--mnchen-3ya.de': 'http://xn--mnchen-3ya.de',
        'http://user:password@nas.local:4533':
            'http://user:password@nas.local:4533',
        'HTTP://NAS.LOCAL:4533': 'http://nas.local:4533',
        'http://nas.local/navidrome?x=1': 'http://nas.local/navidrome',
        // A newline and the invisible marks a chat app adds around a link.
        'nas.local\n': 'http://nas.local',
        'nas.local\u200B': 'http://nas.local',
        '\u200Fnas.local\u200E': 'http://nas.local',
        'na\u200Bs.local': 'http://nas.local',
        // A name outside ASCII, as the client encodes it.
        'müsik.example.de': 'http://m%C3%BCsik.example.de',
        // The root dot names the same machine.
        'nas.example.org.': 'http://nas.example.org.',
        ' http://nas.local/navidrome/ ': 'http://nas.local/navidrome',
      };
      for (final MapEntry(key: typed, value: expected) in accepted.entries) {
        expect(ServerSetupService.normalizeUrl(typed)?.toString(), expected,
            reason: '"$typed" is a real address');
      }
      // The exact canonical form of a name outside ASCII is not the point; that
      // it is a name at all is. Uri encodes it, and the form asks again if it is
      // not.
      for (final name in [
        'موسيقى.example',
        '音乐.example',
        'музыка.example',
        'संगीत.example', // combining marks
      ]) {
        expect(ServerSetupService.normalizeUrl(name), isNotNull,
            reason: '"$name" is a real name');
      }
      expect(
          ServerSetupService.normalizeUrl('${'a' * 63}.example.org'), isNotNull,
          reason: 'a full-length label is still a name');
    });

    test('text that cannot be an address is not one', () {
      for (final typed in [
        'nonsense address!!',
        'http://nonsense address!!',
        'a host with spaces',
        'müsik .example.de',
        'http://',
        'nas.local:99999',
        'http://nas.local:65536',
        'nas..local',
        'ftp://nas.local',
        '\u200B',
      ]) {
        expect(ServerSetupService.normalizeUrl(typed), isNull,
            reason: '"$typed" cannot be a server address');
      }
      expect(ServerSetupService.validateAddress('nonsense address!!'),
          'Enter your server address',
          reason: 'the form says it in its own words');
    });

    test('a stored endpoint from an older build is repaired on load', () {
      final e = ServerEndpoint.fromJson(
          {'label': 'Home', 'url': 'http://192.168.50.129:4533?#'});
      expect(e.url.toString(), 'http://192.168.50.129:4533');
    });
  });

  group('the name given to the first address', () {
    // A friend signed in with the public address and the Your server page called
    // it "Home" (2026-10-17): it is not home, it is the door from anywhere.
    test('a home-network address is Home', () {
      expect(
          ServerSetupService.firstAddressLabel(
              Uri.parse('http://192.168.1.10:4533')),
          'Home');
      expect(
          ServerSetupService.firstAddressLabel(Uri.parse('http://nas.local')),
          'Home');
    });

    test('an https address is "Server", not "Home"', () {
      expect(
          ServerSetupService.firstAddressLabel(
              Uri.parse('https://music.tail5678.ts.net')),
          'Server');
    });
  });
}
