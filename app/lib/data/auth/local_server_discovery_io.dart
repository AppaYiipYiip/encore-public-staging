import 'dart:io' show Platform;

import 'package:flutter/services.dart';
import 'package:multicast_dns/multicast_dns.dart';

import '../../core/logger.dart';
import 'local_server_discovery.dart';

const _service = '_encore._tcp.local';
const _multicast = MethodChannel('app.encore/multicast');

Future<void> _holdMulticast(bool hold) async {
  if (!Platform.isAndroid) return;
  try {
    await _multicast.invokeMethod<void>(hold ? 'acquire' : 'release');
  } on MissingPluginException {
    // Desktop has no multicast lock.
  } on PlatformException catch (error) {
    Log.warn('connect', 'the Wi-Fi multicast lock could not be changed', error);
  }
}

String _instanceName(String domain) {
  final cut = domain.split('._encore._tcp').first;
  return cut.replaceAll(r'\032', ' ').replaceAll(r'\.', '.').trim();
}

String? _txtValue(String text, String key) {
  final match =
      RegExp('(?:^|[\\s\\n\\r\\x00])$key=([^\\n\\r\\x00]*)').firstMatch(text);
  final value = match?.group(1)?.trim();
  return (value == null || value.isEmpty) ? null : value;
}

Future<List<DiscoveredServer>> findLocalServers() async {
  final client = MDnsClient();
  final found = <String, DiscoveredServer>{};
  await _holdMulticast(true);
  await client.start();
  try {
    await for (final pointer in client.lookup<PtrResourceRecord>(
      ResourceRecordQuery.serverPointer(_service),
      timeout: const Duration(seconds: 2),
    )) {
      var name = _instanceName(pointer.domainName);
      String? serverId;
      await for (final txt in client.lookup<TxtResourceRecord>(
        ResourceRecordQuery.text(pointer.domainName),
        timeout: const Duration(milliseconds: 700),
      )) {
        final fromTxt = _txtValue(txt.text, 'name');
        if (fromTxt != null && fromTxt.isNotEmpty) name = fromTxt;
        final fromId = _txtValue(txt.text, 'id');
        if (fromId != null && fromId.isNotEmpty) serverId = fromId;
      }
      if (name.isEmpty) continue;
      await for (final service in client.lookup<SrvResourceRecord>(
        ResourceRecordQuery.service(pointer.domainName),
        timeout: const Duration(milliseconds: 700),
      )) {
        if (service.port < 1 || service.port > 65535) continue;
        await for (final record in client.lookup<IPAddressResourceRecord>(
          ResourceRecordQuery.addressIPv4(service.target),
          timeout: const Duration(milliseconds: 700),
        )) {
          final host = record.address.address;
          if (host == '0.0.0.0' || host.startsWith('127.')) continue;
          final uri = Uri(scheme: 'http', host: host, port: service.port);
          found[uri.toString()] =
              DiscoveredServer(name: name, address: uri, serverId: serverId);
        }
      }
      if (found.length >= 8) break;
    }
    return found.values.toList(growable: false);
  } finally {
    client.stop();
    await _holdMulticast(false);
  }
}
