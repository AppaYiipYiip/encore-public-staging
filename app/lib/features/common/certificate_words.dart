import '../../core/result.dart';
import '../../data/sync/server_identity.dart';

/// The sentence for [problem], word for word from sign-in rules 32 and 33.
String certificateSentence(CertificateProblem problem) => switch (problem) {
      CertificateProblem.notTrusted =>
        "This server's certificate is not trusted. Ask the Host.",
      CertificateProblem.dates =>
        "The server's certificate has expired, or this phone's date is wrong. "
            "Check the phone's date; if it is right, tell the Host.",
    };

/// The certificate's words for a failed probe, or `null` when [failure] was
/// not a certificate: every page that shows a probe's failure uses this, so
/// none of them can blame the address for a certificate.
String? certificateWords(AppFailure? failure) {
  final problem = certificateProblemOf(failure?.cause);
  return problem == null ? null : certificateSentence(problem);
}
