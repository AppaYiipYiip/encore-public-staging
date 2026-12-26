import 'local_server_discovery_stub.dart'
    if (dart.library.io) 'local_server_discovery_io.dart' as platform;

/// A local DNS-SD result is only a candidate. Callers still run the normal
/// server identity probe and sign-in before sending credentials.
class DiscoveredServer {
  const DiscoveredServer(
      {required this.name, required this.address, this.serverId});

  final String name;
  final Uri address;

  /// The id the advertisement claimed. Worth nothing until the address proves the key.
  final String? serverId;
}

class LocalServerDiscovery {
  const LocalServerDiscovery();

  Future<List<DiscoveredServer>> find() => platform.findLocalServers();
}
