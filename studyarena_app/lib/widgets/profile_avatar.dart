import 'package:flutter/material.dart';

import '../core/models.dart';
import 'net_picture.dart';

class ProfileAvatar extends StatelessWidget {
  const ProfileAvatar({super.key, required this.profile, this.radius = 24});

  final Profile profile;
  final double radius;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final url = profile.pictureUrl;
    return CircleAvatar(
      radius: radius,
      backgroundColor: scheme.primaryContainer,
      foregroundImage: url == null ? null : netPicture(url),
      child: Text(
        profile.initials,
        style: TextStyle(
          fontSize: radius * 0.8,
          color: scheme.onPrimaryContainer,
        ),
      ),
    );
  }
}
