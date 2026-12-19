import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../core/models.dart';
import '../core/session.dart';
import '../widgets/common.dart';
import '../widgets/profile_avatar.dart';

/// Create a profile, or edit / delete one when [profileId] is given.
class ProfileFormScreen extends StatefulWidget {
  const ProfileFormScreen({super.key, this.profileId});

  final int? profileId;

  @override
  State<ProfileFormScreen> createState() => _ProfileFormScreenState();
}

class _ProfileFormScreenState extends State<ProfileFormScreen> {
  final _form = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _school = TextEditingController();
  final _bio = TextEditingController();
  String? _grade;
  Uint8List? _picture;
  String? _pictureName;
  Profile? _existing;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final session = context.read<Session>();
    _existing = session.profiles
        .where((p) => p.id == widget.profileId)
        .firstOrNull;
    if (_existing != null) {
      _name.text = _existing!.name;
      _school.text = _existing!.school;
      _bio.text = _existing!.bio;
      _grade = profileGrades.contains(_existing!.grade)
          ? _existing!.grade
          : null;
    }
  }

  @override
  void dispose() {
    _name.dispose();
    _school.dispose();
    _bio.dispose();
    super.dispose();
  }

  Future<void> _pickPicture() async {
    final file = await ImagePicker().pickImage(
      source: ImageSource.gallery,
      maxWidth: 600,
      imageQuality: 85,
    );
    if (file == null) return;
    final bytes = await file.readAsBytes();
    setState(() {
      _picture = bytes;
      _pictureName = file.name;
    });
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    final session = context.read<Session>();
    try {
      await session.api.saveProfile(
        id: _existing?.id,
        fields: {
          'name': _name.text.trim(),
          'school': _school.text.trim(),
          'grade': _grade!,
          'bio': _bio.text.trim(),
        },
        picture: _picture,
        pictureName: _pictureName,
      );
      await session.refresh();
      if (mounted) context.pop();
    } catch (e) {
      if (mounted) showError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _delete() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text('Delete ${_existing!.name}?'),
        content: const Text('Their shelf and reading history will be removed.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Delete'),
          ),
        ],
      ),
    );
    if (ok != true || !mounted) return;
    final session = context.read<Session>();
    try {
      await session.api.deleteProfile(_existing!.id);
      if (session.activeProfile?.id == _existing!.id) {
        await session.selectProfile(null);
      }
      await session.refresh();
      if (mounted) context.pop();
    } catch (e) {
      if (mounted) showError(context, e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final editing = _existing != null;
    return Scaffold(
      appBar: AppBar(
        title: Text(editing ? 'Edit profile' : 'New profile'),
        actions: [
          if (editing)
            IconButton(
              tooltip: 'Delete profile',
              icon: const Icon(Icons.delete_outline),
              onPressed: _busy ? null : _delete,
            ),
        ],
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: CenteredBody(
          child: Form(
            key: _form,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Center(
                  child: InkWell(
                    customBorder: const CircleBorder(),
                    onTap: _pickPicture,
                    child: Stack(
                      children: [
                        if (_picture != null)
                          CircleAvatar(
                            radius: 48,
                            backgroundImage: MemoryImage(_picture!),
                          )
                        else if (_existing != null)
                          ProfileAvatar(profile: _existing!, radius: 48)
                        else
                          const CircleAvatar(
                            radius: 48,
                            child: Icon(Icons.person, size: 48),
                          ),
                        const Positioned(
                          right: 0,
                          bottom: 0,
                          child: CircleAvatar(
                            radius: 16,
                            child: Icon(Icons.photo_camera, size: 18),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 24),
                TextFormField(
                  controller: _name,
                  decoration: const InputDecoration(labelText: 'Name'),
                  maxLength: 50,
                  validator: (v) =>
                      v != null && v.trim().isNotEmpty ? null : 'Required',
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: _school,
                  decoration: const InputDecoration(labelText: 'School'),
                  maxLength: 50,
                  validator: (v) =>
                      v != null && v.trim().isNotEmpty ? null : 'Required',
                ),
                const SizedBox(height: 8),
                DropdownButtonFormField<String>(
                  initialValue: _grade,
                  decoration: const InputDecoration(labelText: 'Grade'),
                  items: [
                    for (final g in profileGrades)
                      DropdownMenuItem(value: g, child: Text(g)),
                  ],
                  onChanged: (g) => setState(() => _grade = g),
                  validator: (v) => v == null ? 'Choose a grade' : null,
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _bio,
                  decoration: const InputDecoration(
                    labelText: 'About (optional)',
                  ),
                  maxLines: 3,
                  maxLength: 500,
                ),
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: _busy ? null : _save,
                  child: Padding(
                    padding: const EdgeInsets.symmetric(vertical: 12),
                    child: Text(editing ? 'Save changes' : 'Create profile'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
