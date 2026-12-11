"""Shows namedtuple values in signatures with their own repr.

discord's enum members are namedtuples whose repr is ``<PrivacyLevel.closed: 2>``.
Sphinx 8's ``object_description`` spells out every tuple item by item, so a
default such as ``privacy_level=PrivacyLevel.closed`` was rendered as
``('closed', 2)``. This restores the repr for namedtuples, as older Sphinx did.
"""

from typing import Any

import sphinx.ext.autodoc
import sphinx.util.inspect

_object_description = sphinx.util.inspect.object_description


def object_description(obj: Any, **kwargs: Any) -> str:
    # kwargs passes on _seen, which some 7.x releases don't take
    if isinstance(obj, tuple) and hasattr(type(obj), '_fields'):
        return sphinx.util.inspect.memory_address_re.sub('', repr(obj)).replace('\n', ' ')
    return _object_description(obj, **kwargs)


def setup(app):
    # stringify_signature looks the function up in its module on every call
    sphinx.util.inspect.object_description = object_description
    sphinx.ext.autodoc.object_description = object_description
    return {'parallel_read_safe': True}
