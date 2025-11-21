// File: kyc_gen_sdk/lib/kyc_gen_sdk.dart

import 'package:flutter/material.dart';
import 'src/ui/kyc_orchestrator.dart';

class KycGen {
  final String serverUrl;
  final String claimedName;
  final String phoneNumber;

  /// [serverUrl] : Your Python backend URL (e.g., http://192.168.1.5:5000)
  /// [claimedName] : The name user entered in registration (for matching)
  /// [phoneNumber] : User's phone for audit logs
  KycGen({
    required this.serverUrl,
    required this.claimedName,
    required this.phoneNumber,
  });

  /// Starts the Verification Flow.
  /// [onResult] returns TRUE if verified, FALSE if rejected/fraud.
  void startVerification(BuildContext context, {required Function(bool) onResult}) {
    Navigator.push(
      context,
      MaterialPageRoute(
        builder: (context) => KycOrchestrator(
          serverUrl: serverUrl,
          claimedName: claimedName,
          phoneNumber: phoneNumber,
          onComplete: onResult,
        ),
      ),
    );
  }
}