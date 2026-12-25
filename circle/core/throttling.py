class ReadThrottleMixin:
    """Throttle GET and HEAD with the read scope; writes use write_throttle_scope."""

    write_throttle_scope = None

    @property
    def throttle_scope(self):
        if self.request.method in ('GET', 'HEAD'):
            return 'reads' if self.request.user.is_authenticated else 'anon'
        return self.write_throttle_scope
