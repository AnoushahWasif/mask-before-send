from functools import partial

from hypothesis import settings

from mask_before_send import RULES, mask

# A slow machine isn't a failure.
settings.register_profile("untimed", deadline=None)
settings.load_profile("untimed")

# Most tests are about the rules and shouldn't need a 1 GB model.
mask_with_rules = partial(mask, recognizers=RULES)
