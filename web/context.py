from api.subscriptions import renewal_status
from learning import achievements
from learning.services import stats_payload, trophy_celebrations

from .views import active_profile


def shell(request):
    """The chosen profile and its streak/XP for the top app bar, plus any celebrations to play."""
    if request.path.startswith(('/admin', '/api', '/static', '/media')):
        return {}
    profile = active_profile(request)
    if profile is None:
        return {}
    celebrate = []
    if not request.path.startswith('/parents'):  # keep the child's surprises for the child
        celebrate = request.session.pop('celebrate', []) if hasattr(request, 'session') else []
        celebrate += trophy_celebrations(achievements.pop_unseen(profile))
    return {'me': profile, 'bar': stats_payload(profile), 'celebrate': celebrate,
            'renewal': renewal_status(request.user)}
