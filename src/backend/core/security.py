from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from uuid import UUID


class TokenStore:
    def __init__(self, ttl_seconds=8 * 60 * 60):
        self.ttl_seconds = ttl_seconds
        self.tokens = {}
        self.lock = Lock()

    def issue(self, user_id):
        token = token_urlsafe(32)
        now = monotonic()
        with self.lock:
            self.tokens = {key: value for key, value in self.tokens.items() if value[1] > now}
            self.tokens[token] = (UUID(str(user_id)), now + self.ttl_seconds)
        return token

    def authenticate(self, token):
        with self.lock:
            entry = self.tokens.get(token)
            if entry is None:
                return None
            user_id, expires_at = entry
            if monotonic() >= expires_at:
                self.tokens.pop(token, None)
                return None
            return user_id

    def revoke(self, token):
        with self.lock:
            self.tokens.pop(token, None)
