import 'cached_catalogue_client.dart';
import 'catalogue_models.dart';
import 'deezer_client.dart';

/// The catalogue of a **plain music server** (one that is not an Encore
/// server): the phone asks the outside catalogue itself, as it always did.
///
/// This is the ONLY place the outside catalogue client is made, and the
/// architecture test says so (`test/architecture_test.dart`): on an Encore
/// server the phone talks only to its own server (`EncoreCatalogueClient` in
/// `encore_catalogue_client.dart`), never to this one, not even as a fallback
/// (docs/11 ADR-R38).
CatalogueClient plainServerCatalogue({bool cached = true}) {
  final client = DeezerClient();
  return cached ? CachedCatalogueClient(client) : client;
}
