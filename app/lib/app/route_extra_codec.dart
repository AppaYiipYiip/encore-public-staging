import 'dart:convert';

import '../domain/invite_link.dart';

/// What a route was given (`extra`) is written down and read back every time the router refreshes (the saved server changes, say).
/// Without a codec go_router keeps only plain JSON values: an object is dropped, and a page that cannot do without it - the join
/// page and its invitation - is left with nothing to show. Plain values pass through; any other object is still dropped, which is
/// right for the catalogue pages: they fetch what they were handed again.
///
/// It is kept in memory only (the router has no restoration id), so an invitation's code is not written to the phone.
class RouteExtraCodec extends Codec<Object?, Object?> {
  const RouteExtraCodec();

  @override
  Converter<Object?, Object?> get encoder => const _Encoder();

  @override
  Converter<Object?, Object?> get decoder => const _Decoder();
}

class _Encoder extends Converter<Object?, Object?> {
  const _Encoder();

  @override
  Object? convert(Object? input) => switch (input) {
        final InviteLink link => <String, Object?>{
            'server': '${link.server}',
            'code': link.code,
            'behindPeoplePrefix': link.behindPeoplePrefix,
            'encore': link.encore,
            'serverId': link.serverId,
            if (link.home != null) 'home': '${link.home}',
          },
        String() || num() || bool() => input,
        _ => null,
      };
}

class _Decoder extends Converter<Object?, Object?> {
  const _Decoder();

  @override
  Object? convert(Object? input) => switch (input) {
        {
          'server': final String server,
          'code': final String code,
          'behindPeoplePrefix': final bool behindPeoplePrefix,
          'encore': final bool encore,
          'serverId': final String? serverId,
        } =>
          InviteLink(
            server: Uri.parse(server),
            code: code,
            behindPeoplePrefix: behindPeoplePrefix,
            encore: encore,
            serverId: serverId,
            home: switch ((input as Map)['home']) {
              final String home => Uri.parse(home),
              _ => null,
            },
          ),
        _ => input,
      };
}
