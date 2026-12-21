"""A stand-in for requests.Session that answers like Facebook, Instagram and LinkedIn."""


class Resp:
    def __init__(self, status=200, data=None, headers=None, text=""):
        self.status_code, self._data, self.headers, self.text = status, data, headers or {}, text

    def json(self):
        if self._data is None:
            raise ValueError("no json")
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, fail=()):
        self.calls, self.fail = [], set(fail)
        self.headers = {}

    def _record(self, method, url, **kw):
        files = kw.get("files")
        if files:
            kw["files"] = {k: (v[0], len(v[1].read()), v[2]) for k, v in files.items()}
        if hasattr(kw.get("data"), "read"):
            kw["data"] = len(kw["data"].read())
        self.calls.append((method, url, kw))

    def head(self, url, **kw):
        self._record("HEAD", url, **kw)
        return Resp(200, headers={"content-type": "image/jpeg"})

    def get(self, url, **kw):
        self._record("GET", url, **kw)
        if kw.get("params", {}).get("fields", "").startswith("status_code"):
            return Resp(200, {"status_code": "FINISHED"})
        if "permalink" in kw.get("params", {}).get("fields", ""):
            return Resp(200, {"permalink": "https://www.instagram.com/p/FAKE/"})
        return Resp(404, {"error": "unexpected GET"})

    def put(self, url, **kw):
        self._record("PUT", url, **kw)
        return Resp(201)

    def post(self, url, **kw):
        self._record("POST", url, **kw)
        if "linkedin" in self.fail and "api.linkedin.com/rest/posts" in url:
            return Resp(422, {"message": "simulated LinkedIn failure"})
        if url.endswith("/photos"):
            return Resp(200, {"id": "PHOTO1", "post_id": "PAGE_POST1"})
        if url.endswith("/media"):
            return Resp(200, {"id": "CONTAINER1"})
        if url.endswith("/media_publish"):
            return Resp(200, {"id": "IGMEDIA1"})
        if "images?action=initializeUpload" in url:
            return Resp(200, {"value": {"uploadUrl": "https://upload.linkedin.example/abc",
                                        "image": "urn:li:image:IMG1"}})
        if url.endswith("/rest/posts"):
            return Resp(201, {}, headers={"x-restli-id": "urn:li:share:999"})
        return Resp(404, {"error": f"unexpected POST {url}"})
