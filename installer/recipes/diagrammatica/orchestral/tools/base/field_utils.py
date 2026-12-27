"""See tool.py: a field of a tool is its default value."""


def RuntimeField(default=None, default_factory=None, **_):
    return default_factory() if default_factory else default


StateField = RuntimeField
