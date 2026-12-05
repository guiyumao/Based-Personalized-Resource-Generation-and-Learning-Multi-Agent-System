import json, os, pathlib, ssl, urllib.request, urllib.error, uuid
base = os.getenv("SMOKE_BASE_URL", "http://localhost:18991")
ca_file = os.getenv("SMOKE_TLS_CA_FILE")
tls_context = ssl.create_default_context(cafile=ca_file) if ca_file else None
settings = dict(line.split("=", 1) for line in pathlib.Path(__file__).with_name(".env").read_text(encoding="utf-8-sig").splitlines() if line and not line.startswith("#") and "=" in line)

def req(path, expected=200, payload=None, token=None, method=None, data=None, content_type="application/json"):
    headers = {"Content-Type": content_type}
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        data = json.dumps(payload).encode()
    request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        response = urllib.request.urlopen(request, timeout=10, context=tls_context)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        body = response.read()
        assert response.status == expected, (path, response.status, expected, body[:250])
        return json.loads(body) if response.headers.get_content_type() == "application/json" else body

def main():
    for name in ("user", "agent", "resource", "evaluation", "teacher", "system"):
        assert isinstance(req(f"/api/{name}/health"), dict)
    assert req("/health") == b"ok"
    assert b"<html" in req("/student/resources")
    req("/api/agent/docs", 404)
    req("/api/agent/assistant/capabilities", 401)
    def login(name, password):
        return req("/api/user/users/login", payload={"username": name, "password": password})
    admin = login(settings["DEFAULT_ADMIN_USERNAME"], settings["DEFAULT_ADMIN_PASSWORD"])
    assert admin["role"] == "admin"
    req("/api/agent/assistant/capabilities", token=admin["access_token"])
    secret = uuid.uuid4().hex
    def user(role):
        name = f"smoke_{role}_{uuid.uuid4().hex[:8]}"
        req("/api/user/users", 201, payload={"username": name, "password": secret, "role": role}, token=admin["access_token"])
        return login(name, secret)
    teacher, student, outsider = user("teacher"), user("student"), user("student")
    t, s, o = (x["access_token"] for x in (teacher, student, outsider))
    prefix = "/api/teacher/teacher"
    class_id = req(prefix+"/classes", token=t, payload={"name":"Smoke class","subject":"Math"})["data"]["id"]
    req(prefix+f"/classes/{class_id}/enrollments", token=t, payload={"student_user_id":student["user_id"]})
    assignment_id = req(prefix+"/homework/assign", token=t, payload={"class_id":class_id,"title":"Smoke assignment","description":"Answer and attach a file"})["data"]["id"]
    student_item = prefix+f"/students/me/homework/{assignment_id}"
    boundary = uuid.uuid4().hex
    body = b"sample homework"
    data = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="answer.txt"\r\nContent-Type: text/plain\r\n\r\n'.encode() + body + f'\r\n--{boundary}--\r\n'.encode())
    file_id = req(student_item+"/attachments", 201, token=s, data=data, content_type=f"multipart/form-data; boundary={boundary}")["data"]["id"]
    submission_id = req(student_item+"/submit", token=s, payload={"content":"My answer","attachment_ids":[file_id]})["data"]["id"]
    download = prefix+f"/homework/attachments/{file_id}"
    assert req(download, token=s) == body
    assert req(download, token=t) == body
    req(download, 403, token=o)
    req(download, 401)
    req(prefix+f"/homework/{submission_id}/review", token=t, payload={"score":85,"comment":"Checked"})
    print("PASS SPA, ingress health (6 APIs), docs 404, agent JWT, class/assignment/submission/review, attachment bytes and access")


    return {
        "accounts": [teacher["username"], student["username"], outsider["username"]],
        "password": secret, "download": download, "body": body,
    }


if __name__ == "__main__":
    main()
