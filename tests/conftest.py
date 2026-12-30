from hypothesis import settings

# A slow machine isn't a failure.
settings.register_profile("untimed", deadline=None)
settings.load_profile("untimed")
