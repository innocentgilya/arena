from whitenoise.storage import CompressedManifestStaticFilesStorage


class StaticStorage(CompressedManifestStaticFilesStorage):
    """The admin theme asks for a folder ("vendor/bootswatch"), which is not a file in the
    manifest. Give its plain address back instead of failing the whole page."""
    manifest_strict = False

    def stored_name(self, name):
        try:
            return super().stored_name(name)
        except ValueError:
            return name
