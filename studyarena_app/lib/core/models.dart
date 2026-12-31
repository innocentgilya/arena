import 'config.dart';

class Plan {
  Plan.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      name = j['name'] as String,
      price = double.tryParse(j['price'].toString()) ?? 0,
      description = (j['description'] ?? '') as String,
      maxProfiles = j['max_profiles'] as int,
      maxDevices = j['max_devices'] as int,
      durationDays = j['duration_days'] as int;

  final int id;
  final String name;
  final double price;
  final String description;
  final int maxProfiles;
  final int maxDevices;
  final int durationDays;
}

class Subscription {
  Subscription.fromJson(Map<String, dynamic> j)
    : plan = Plan.fromJson(j['plan'] as Map<String, dynamic>),
      validUntil = DateTime.parse(j['valid_until'] as String);

  final Plan plan;
  final DateTime validUntil;
}

/// Where the plan stands, for the renew banner: active, ending (soon), expired (recently) or none.
class Renewal {
  Renewal.fromJson(Map<String, dynamic> j)
    : state = (j['state'] ?? 'none') as String,
      daysLeft = j['days_left'] as int?,
      plan = (j['plan'] ?? '') as String,
      validUntil = j['valid_until'] == null
          ? null
          : DateTime.parse(j['valid_until'] as String);

  const Renewal.none()
    : state = 'none',
      daysLeft = null,
      plan = '',
      validUntil = null;

  final String state;
  final int? daysLeft;
  final String plan;
  final DateTime? validUntil;

  bool get needsAttention => state == 'ending' || state == 'expired';
  bool get expired => state == 'expired';
}

class AppUser {
  AppUser.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      email = j['email'] as String,
      username = j['username'] as String,
      profileCount = (j['profile_count'] ?? 0) as int,
      renewal = j['renewal'] == null
          ? const Renewal.none()
          : Renewal.fromJson(j['renewal'] as Map<String, dynamic>),
      subscription = j['subscription'] == null
          ? null
          : Subscription.fromJson(j['subscription'] as Map<String, dynamic>);

  final int id;
  final String email;
  final String username;
  final int profileCount;
  final Subscription? subscription;
  final Renewal renewal;

  bool get isSubscribed => subscription != null;
}

class Profile {
  Profile.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      name = j['name'] as String,
      bio = (j['bio'] ?? '') as String,
      school = (j['school'] ?? '') as String,
      grade = (j['grade'] ?? '') as String,
      birthDate = j['birth_date'] as String?,
      pictureUrl = absoluteMediaUrl(j['profile_picture'] as String?);

  final int id;
  final String name;
  final String bio;
  final String school;
  final String grade;
  final String? birthDate;
  final String? pictureUrl;

  String get initials =>
      name.trim().isEmpty ? '?' : name.trim()[0].toUpperCase();
}

enum ItemKind { book, pastPaper }

/// A book or a past paper: both are PDFs with a cover in the catalog.
class LibraryItem {
  LibraryItem.fromJson(Map<String, dynamic> j, this.kind)
    : id = j['id'] as int,
      title = j['title'] as String,
      author = j['author'] as String?,
      grade = j['grade'] as String,
      gradeLabel = (j['grade_label'] ?? j['grade']) as String,
      subject = j['subject'] as String,
      coverUrl = absoluteMediaUrl(j['book_cover'] as String?);

  final ItemKind kind;
  final int id;
  final String title;
  final String? author;
  final String grade;
  final String gradeLabel;
  final String subject;
  final String? coverUrl;

  String get apiPath => kind == ItemKind.book ? 'books' : 'past-papers';
  String get routeKind => kind == ItemKind.book ? 'book' : 'paper';
}

class ShelfItem {
  ShelfItem.fromJson(Map<String, dynamic> j)
    : book = LibraryItem.fromJson(
        j['book'] as Map<String, dynamic>,
        ItemKind.book,
      ),
      current = j['current'] as bool,
      read = j['read'] as bool;

  final LibraryItem book;
  final bool current;
  final bool read;
}

class Answer {
  Answer.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      responderName = (j['responder_name'] ?? '') as String,
      text = j['answer_text'] as String,
      explanation = (j['explanation'] ?? '') as String,
      createdAt = DateTime.parse(j['created_at'] as String);

  final int id;
  final String responderName;
  final String text;
  final String explanation;
  final DateTime createdAt;
}

class Question {
  Question.fromJson(Map<String, dynamic> j)
    : id = j['id'] as int,
      inquirerName = (j['inquirer_name'] ?? '') as String,
      subject = j['subject'] as String,
      topic = j['topic'] as String,
      text = j['question_text'] as String,
      explanation = (j['explanation'] ?? '') as String,
      diagramUrl = absoluteMediaUrl(j['diagram'] as String?),
      createdAt = DateTime.parse(j['created_at'] as String),
      answers = [
        for (final a in (j['answers'] as List? ?? const []))
          Answer.fromJson(a as Map<String, dynamic>),
      ];

  final int id;
  final String inquirerName;
  final String subject;
  final String topic;
  final String text;
  final String explanation;
  final String? diagramUrl;
  final DateTime createdAt;
  final List<Answer> answers;
}

const profileGrades = [
  'Grade 1',
  'Grade 2',
  'Grade 3',
  'Grade 4',
  'Grade 5',
  'Grade 6',
  'Grade 7',
  'Grade 8',
  'Grade 9',
  'Grade 10',
  'Grade 11',
  'Grade 12',
  'Form 1',
  'Form 2',
  'Form 3',
  'Form 4',
];

/// The classes with maths levels, offered at sign-up.
const signUpClasses = [
  'Form 1',
  'Form 2',
  'Form 3',
  'Form 4',
  'Grade 7',
  'Grade 8',
  'Grade 9',
];

/// Book grades are stored as "1".."12" on the server.
const bookGrades = [
  '1',
  '2',
  '3',
  '4',
  '5',
  '6',
  '7',
  '8',
  '9',
  '10',
  '11',
  '12',
];
