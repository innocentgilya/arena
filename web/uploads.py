from django.core.cache import cache
from storages.backends.gcloud import GoogleCloudStorage


class UploadStorage(GoogleCloudStorage):
    """Uploads in Cloud Storage. A signed link is new every time it is made, which would make
    browsers download the same picture again on every page, so each link is used for an hour."""

    def url(self, name, parameters=None):
        if parameters:
            return super().url(name, parameters)
        key = f'upload-link:{self.bucket_name}:{name}'.replace(' ', '%20')[:240]
        link = cache.get(key)
        if link is None:
            link = super().url(name)
            cache.set(key, link, 3600)  # links last two hours
        return link
