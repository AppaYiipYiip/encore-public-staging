import 'dart:async';
import 'dart:js_interop';

import 'package:web/web.dart' as web;

import '../../core/logger.dart';
import 'encore_live.dart';

/// The browser's live channel: its own `WebSocket`. The server asks nothing of the address (the device token is the first message), so
/// the protocol is the phone's exactly.
Future<LiveSocket> openLiveSocket(Uri uri) async {
  final socket = web.WebSocket(uri.toString());
  final live = _WebLiveSocket(socket);
  try {
    await live._opened.future.timeout(const Duration(seconds: 10));
  } on Object catch (error) {
    Log.debug(
        'encore-live', 'the live channel did not open: ${error.runtimeType}');
    socket.close();
    rethrow;
  }
  return live;
}

class _WebLiveSocket implements LiveSocket {
  _WebLiveSocket(this._socket) {
    _socket.onopen = ((web.Event _) {
      if (!_opened.isCompleted) _opened.complete();
    }).toJS;
    _socket.onmessage = ((web.MessageEvent event) {
      // Text frames only, as the phone's channel reads them.
      final Object? data = event.data.dartify();
      if (data is String) _messages.add(data);
    }).toJS;
    _socket.onclose = ((web.CloseEvent event) {
      _closeCode = event.code;
      _closeReason = event.reason;
      if (!_opened.isCompleted) {
        _opened.completeError(StateError('the live channel did not open'));
      }
      unawaited(_messages.close());
    }).toJS;
  }

  final web.WebSocket _socket;
  final Completer<void> _opened = Completer<void>();
  final StreamController<String> _messages = StreamController<String>();
  int? _closeCode;
  String? _closeReason;

  @override
  Stream<String> get messages => _messages.stream;

  @override
  void send(String text) => _socket.send(text.toJS);

  @override
  int? get closeCode => _closeCode;

  @override
  String? get closeReason => _closeReason;

  @override
  Future<void> close() async => _socket.close();
}
