// File: kyc_gen_sdk/lib/src/ui/kyc_orchestrator.dart

import 'dart:io';
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:http/http.dart' as http;

class KycOrchestrator extends StatefulWidget {
  final String serverUrl;
  final String claimedName;
  final String phoneNumber;
  final Function(bool) onComplete;

  const KycOrchestrator({
    Key? key,
    required this.serverUrl,
    required this.claimedName,
    required this.phoneNumber,
    required this.onComplete,
  }) : super(key: key);

  @override
  State<KycOrchestrator> createState() => _KycOrchestratorState();
}

class _KycOrchestratorState extends State<KycOrchestrator> {
  final ImagePicker _picker = ImagePicker();
  File? _idCardImage;
  File? _selfieImage;

  bool _isUploading = false;
  bool _isChatting = false;

  // Backend Data
  String? _verificationId;
  String? _challengeQuestion;

  // Chat State
  final TextEditingController _answerController = TextEditingController();
  Stopwatch _stopwatch = Stopwatch();

  // --- 1. PICK IMAGES ---
  Future<void> _pickImage(bool isIdCard) async {
    final XFile? image = await _picker.pickImage(
      source: ImageSource.camera, // Force Camera for security
      imageQuality: 50, // Compress for speed
    );

    if (image != null) {
      setState(() {
        if (isIdCard) _idCardImage = File(image.path);
        else _selfieImage = File(image.path);
      });
    }
  }

  // --- 2. UPLOAD & START AI ---
  Future<void> _uploadAndAnalyze() async {
    if (_idCardImage == null || _selfieImage == null) return;

    setState(() => _isUploading = true);

    try {
      var request = http.MultipartRequest('POST', Uri.parse('${widget.serverUrl}/kyc/start'));

      request.fields['claimed_name'] = widget.claimedName;
      request.fields['phone'] = widget.phoneNumber;

      request.files.add(await http.MultipartFile.fromPath('id_card', _idCardImage!.path));
      request.files.add(await http.MultipartFile.fromPath('selfie', _selfieImage!.path));

      var response = await request.send();
      var responseData = await response.stream.bytesToString();
      var json = jsonDecode(responseData);

      if (response.statusCode == 200) {
        setState(() {
          _verificationId = json['verification_id'];
          _challengeQuestion = json['challenge_question'];
          _isUploading = false;
          _isChatting = true; // Move to Chat Mode
          _stopwatch.start(); // Start timer for "Intent" check
        });
      } else {
        _handleFailure("Upload Failed: ${json['error']}");
      }
    } catch (e) {
      _handleFailure("Connection Error: $e");
    }
  }

  // --- 3. VERIFY INTENT (CHAT) ---
  Future<void> _submitAnswer() async {
    _stopwatch.stop();
    int timeTaken = _stopwatch.elapsed.inSeconds;

    setState(() => _isUploading = true); // Show loading again

    try {
      final response = await http.post(
        Uri.parse('${widget.serverUrl}/kyc/verify-intent'),
        headers: {"Content-Type": "application/json"},
        body: jsonEncode({
          "verification_id": _verificationId,
          "answer": _answerController.text,
          "time_taken_seconds": timeTaken
        }),
      );

      final json = jsonDecode(response.body);

      if (json['status'] == 'APPROVED') {
        Navigator.pop(context); // Close SDK screen
        widget.onComplete(true); // SUCCESS CALLBACK
      } else {
        _handleFailure("Rejected: ${json['reason']}");
      }
    } catch (e) {
      _handleFailure("Error: $e");
    }
  }

  void _handleFailure(String reason) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(reason)));
    setState(() => _isUploading = false);
    // Optional: Exit SDK or Reset
    Navigator.pop(context);
    widget.onComplete(false);
  }

  // --- UI BUILDER ---
  @override
  Widget build(BuildContext context) {
    if (_isChatting) return _buildChatUI();

    return Scaffold(
      appBar: AppBar(title: const Text("Identity Verification")),
      body: _isUploading
          ? const Center(child: CircularProgressIndicator())
          : _buildUploadUI(),
    );
  }

  Widget _buildUploadUI() {
    return Padding(
      padding: const EdgeInsets.all(20.0),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Text("1. Upload ID Card", style: TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 10),
          GestureDetector(
            onTap: () => _pickImage(true),
            child: Container(
              height: 150,
              color: Colors.grey[200],
              child: _idCardImage == null
                  ? const Icon(Icons.camera_alt, size: 50)
                  : Image.file(_idCardImage!, fit: BoxFit.cover),
            ),
          ),
          const SizedBox(height: 20),
          const Text("2. Take a Selfie", style: TextStyle(fontWeight: FontWeight.bold)),
          const SizedBox(height: 10),
          GestureDetector(
            onTap: () => _pickImage(false),
            child: Container(
              height: 150,
              color: Colors.grey[200],
              child: _selfieImage == null
                  ? const Icon(Icons.face, size: 50)
                  : Image.file(_selfieImage!, fit: BoxFit.cover),
            ),
          ),
          const Spacer(),
          ElevatedButton(
            onPressed: (_idCardImage != null && _selfieImage != null) ? _uploadAndAnalyze : null,
            child: const Text("Verify Me"),
            style: ElevatedButton.styleFrom(padding: const EdgeInsets.all(15)),
          )
        ],
      ),
    );
  }

  Widget _buildChatUI() {
    return Scaffold(
      appBar: AppBar(title: const Text("Security Check")),
      body: Padding(
        padding: const EdgeInsets.all(20.0),
        child: Column(
          children: [
            const CircleAvatar(
              radius: 30,
              child: Icon(Icons.smart_toy, size: 30),
              backgroundColor: Colors.blueAccent,
            ),
            const SizedBox(height: 20),
            // The AI Question
            Container(
              padding: const EdgeInsets.all(15),
              decoration: BoxDecoration(
                color: Colors.blue[50],
                borderRadius: BorderRadius.circular(10),
              ),
              child: Text(
                _challengeQuestion ?? "Processing...",
                style: const TextStyle(fontSize: 16),
              ),
            ),
            const SizedBox(height: 30),
            TextField(
              controller: _answerController,
              decoration: const InputDecoration(
                hintText: "Type your answer here...",
                border: OutlineInputBorder(),
              ),
            ),
            const Spacer(),
            ElevatedButton(
              onPressed: _submitAnswer,
              child: const Text("Submit Answer"),
              style: ElevatedButton.styleFrom(
                  minimumSize: const Size(double.infinity, 50)
              ),
            )
          ],
        ),
      ),
    );
  }
}