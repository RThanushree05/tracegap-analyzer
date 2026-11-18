from pathlib import Path

path = Path("analyzer.py")

if not path.exists():
    raise SystemExit("ERROR: analyzer.py not found.")

text = path.read_text()

Path("analyzer.py.before-axios-instance").write_text(text)


# ---------------------------------------------------------
# Add axios.create regexes
# ---------------------------------------------------------

if "AXIOS_CREATE_PATTERN = re.compile(" not in text:

    marker = (
        "# ---------------------------------------------------------\n"
        "# HELPER FUNCTIONS\n"
        "# ---------------------------------------------------------"
    )

    patterns = r'''
AXIOS_CREATE_PATTERN = re.compile(
    r"""(?:const|let|var)\s+
        ([A-Za-z_$][\w$]*)\s*=\s*
        axios\.create\s*
        \(\s*\{
        (?P<body>.*?)
        \}\s*\)""",
    re.IGNORECASE | re.VERBOSE | re.DOTALL,
)

AXIOS_BASE_URL_PATTERN = re.compile(
    r"""baseURL\s*:\s*
        ["'`]([^"'`]+)["'`]""",
    re.IGNORECASE | re.VERBOSE,
)


'''

    if marker not in text:
        raise SystemExit("ERROR: helper marker not found.")

    text = text.replace(
        marker,
        patterns + marker,
        1,
    )


# ---------------------------------------------------------
# Replace frontend extraction
# ---------------------------------------------------------

start = text.find("def extract_frontend_calls(")

end = text.find(
    "# ---------------------------------------------------------\n"
    "# BACKEND ROUTE EXTRACTION",
    start,
)

if start == -1 or end == -1:
    raise SystemExit(
        "ERROR: Could not locate extract_frontend_calls()."
    )

new_function = '''def extract_frontend_calls(
    content: str,
    file_path: str
) -> list[dict]:

    calls = []

    # -----------------------------------------------------
    # Direct axios calls:
    # axios.get("/api/users")
    # -----------------------------------------------------

    for match in AXIOS_PATTERN.finditer(content):

        method = match.group(1).upper()
        path = match.group(2)

        calls.append(
            {
                "type": "frontend_request",
                "library": "axios",
                "method": method,
                "path": path,
                "scope": classify_request_path(path),
                "normalizedPath": normalize_path(path),
                "file": file_path,
                "line": get_line_number(
                    content,
                    match.start(),
                ),
                "snippet": get_line_text(
                    content,
                    match.start(),
                ),
            }
        )


    # -----------------------------------------------------
    # axios.create() instances:
    #
    # const api = axios.create({
    #     baseURL: "/api"
    # });
    #
    # api.post("/register")
    # ->
    # POST /api/register
    # -----------------------------------------------------

    axios_instances = {}

    for create_match in AXIOS_CREATE_PATTERN.finditer(
        content
    ):

        instance_name = create_match.group(1)
        body = create_match.group("body") or ""

        base_match = AXIOS_BASE_URL_PATTERN.search(
            body
        )

        if not base_match:
            continue

        axios_instances[instance_name] = (
            base_match.group(1)
        )


    for instance_name, base_url in axios_instances.items():

        instance_pattern = re.compile(
            r"\\b"
            + re.escape(instance_name)
            + r"""\\.(get|post|put|delete|patch)
                \\s*\\(\\s*
                ["'`]([^"'`]+)["'`]""",
            re.IGNORECASE | re.VERBOSE,
        )

        for match in instance_pattern.finditer(
            content
        ):

            method = match.group(1).upper()
            request_path = match.group(2)

            # An absolute URL overrides axios baseURL.
            if (
                request_path.startswith("http://")
                or request_path.startswith("https://")
            ):
                effective_path = request_path

            elif base_url.endswith("/") and request_path.startswith("/"):
                effective_path = (
                    base_url.rstrip("/")
                    + request_path
                )

            elif (
                not base_url.endswith("/")
                and not request_path.startswith("/")
            ):
                effective_path = (
                    base_url
                    + "/"
                    + request_path
                )

            else:
                effective_path = (
                    base_url
                    + request_path
                )

            calls.append(
                {
                    "type": "frontend_request",
                    "library": "axios_instance",
                    "instance": instance_name,
                    "baseURL": base_url,
                    "method": method,
                    "path": effective_path,
                    "originalPath": request_path,
                    "scope": classify_request_path(
                        effective_path
                    ),
                    "normalizedPath": normalize_path(
                        effective_path
                    ),
                    "file": file_path,
                    "line": get_line_number(
                        content,
                        match.start(),
                    ),
                    "snippet": get_line_text(
                        content,
                        match.start(),
                    ),
                }
            )


    # -----------------------------------------------------
    # fetch()
    # -----------------------------------------------------

    for match in FETCH_PATTERN.finditer(content):

        path = match.group(1)
        rest = match.group("rest") or ""

        method_match = METHOD_PATTERN.search(rest)

        if method_match:
            method = method_match.group(1).upper()
        else:
            method = "GET"

        calls.append(
            {
                "type": "frontend_request",
                "library": "fetch",
                "method": method,
                "path": path,
                "scope": classify_request_path(path),
                "normalizedPath": normalize_path(path),
                "file": file_path,
                "line": get_line_number(
                    content,
                    match.start(),
                ),
                "snippet": get_line_text(
                    content,
                    match.start(),
                ),
            }
        )

    return calls


'''

text = (
    text[:start]
    + new_function
    + text[end:]
)


# ---------------------------------------------------------
# Update capability description
# ---------------------------------------------------------

text = text.replace(
    '{"name": "axios baseURL and axios.create instances", "status": "planned"}',
    '{"name": "axios.create instances with literal baseURL", "status": "implemented"}',
)

path.write_text(text)

print("Axios instance/baseURL support added.")
print("Backup: analyzer.py.before-axios-instance")
