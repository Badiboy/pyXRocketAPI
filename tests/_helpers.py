class Response:
    def __init__(self, status_code=200, data=None, text=""):
        self.status_code = status_code
        self._data = data
        self.text = text
        self.content = b"" if data is None else b"json"

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data
