import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';

/// A picture from the server, downloaded once and then kept on the phone.
///
/// Links to uploads are signed, so the part after "?" changes while the picture
/// does not; the plain address is what the phone remembers it by.
/// Never used for book pages, which must not be stored.
ImageProvider netPicture(String url) =>
    CachedNetworkImageProvider(url, cacheKey: url.split('?').first);
