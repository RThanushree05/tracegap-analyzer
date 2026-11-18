const fileInput =
  document.getElementById("projectZip");

const selectedFile =
  document.getElementById("selectedFile");

const uploadButton =
  document.getElementById("uploadButton");

const statusBox =
  document.getElementById("status");

const results =
  document.getElementById("results");


fileInput.addEventListener(
  "change",
  () => {

    selectedFile.textContent =
      fileInput.files[0]
        ? fileInput.files[0].name
        : "No file selected";
  }
);


uploadButton.addEventListener(
  "click",
  async () => {

    const file =
      fileInput.files[0];


    if (!file) {

      showStatus(
        "Choose a ZIP file first.",
        true
      );

      return;
    }


    const formData =
      new FormData();

    formData.append(
      "file",
      file
    );


    uploadButton.disabled = true;

    showStatus(
      "Uploading and reading project...",
      false
    );

    results.classList.add(
      "hidden"
    );


    try {

      const response =
        await fetch(
          "/api/upload",
          {
            method: "POST",
            body: formData
          }
        );


      const data =
        await response.json();


      if (!response.ok) {

        throw new Error(
          data.detail ||
          "Upload failed."
        );
      }


      showStatus(
        "Project inspected successfully.",
        false
      );


      renderResults(data);


    } catch (error) {

      showStatus(
        error.message ||
        "Something went wrong.",
        true
      );

    } finally {

      uploadButton.disabled = false;
    }
  }
);


function showStatus(
  message,
  isError
) {

  statusBox.textContent =
    message;

  statusBox.classList.remove(
    "hidden",
    "error"
  );


  if (isError) {

    statusBox.classList.add(
      "error"
    );
  }
}


function renderResults(data) {

  document.getElementById(
    "projectName"
  ).textContent =
    data.projectName;


  document.getElementById(
    "fileCount"
  ).textContent =
    data.filesScanned;


  const extensionBox =
    document.getElementById(
      "extensions"
    );


  extensionBox.innerHTML = "";


  Object.entries(
    data.languages
  )

    .sort(
      (a, b) =>
        b[1] - a[1]
    )

    .forEach(
      ([language, count]) => {

        const chip =
          document.createElement(
            "span"
          );

        chip.className =
          "chip";

        chip.textContent =
          `${language} · ${count}`;

        extensionBox.appendChild(
          chip
        );
      }
    );


  const fileList =
    document.getElementById(
      "fileList"
    );


  fileList.innerHTML = "";


  data.files.forEach(
    (file) => {

      const row =
        document.createElement(
          "div"
        );

      row.className =
        "file-row";


      const path =
        document.createElement(
          "span"
        );


      let description =
        file.path;


      if (
        file.isSourceCode
      ) {

        description +=
          ` — ${file.language}`;

        if (
          file.lines !== null
        ) {

          description +=
            ` — ${file.lines} lines`;
        }
      }


      path.textContent =
        description;


      const size =
        document.createElement(
          "span"
        );

      size.className =
        "file-size";

      size.textContent =
        formatBytes(
          file.sizeBytes
        );


      row.append(
        path,
        size
      );

      fileList.appendChild(
        row
      );
    }
  );

  const analysisBox =
  document.getElementById(
    "analysisSummary"
  );

const findingsBox =
  document.getElementById(
    "findings"
  );

findingsBox.innerHTML = "";

const analysis = data.analysis;

if (analysis) {

  analysisBox.innerHTML = `
    <strong>Frontend API calls:</strong>
    ${analysis.frontendCallCount}
    <br>

    <strong>Backend routes:</strong>
    ${analysis.backendRouteCount}
    <br>

    <strong>Matched:</strong>
    ${analysis.matched}
    <br>

    <strong>Mismatched:</strong>
    ${analysis.mismatched}
  `;


  analysis.findings.forEach(
    (finding) => {

      const card =
        document.createElement(
          "div"
        );

      card.className =
        "notice";


      const frontend =
        finding.frontend;


      let relatedText =
        "No related backend route found.";


      if (
        finding.possibleRelatedRoute &&
        finding.possibleRelatedRoute.route
      ) {

        const related =
          finding
            .possibleRelatedRoute
            .route;

        relatedText =
          `${related.method} ${related.path}
           — ${related.file}
           — line ${related.line}`;
      }


      card.innerHTML = `
        <strong>
          ${finding.severity}
          —
          ${finding.category}
        </strong>

        <br><br>

        ${finding.message}

        <br><br>

        <strong>Frontend request:</strong><br>

        ${frontend.method}
        ${frontend.path}

        <br>

        ${frontend.file}
        — line ${frontend.line}

        <br><br>

        <strong>
          Possible related backend route:
        </strong>

        <br>

        ${relatedText}

        <br><br>

        <strong>Status:</strong>
        ${finding.status}
      `;


      findingsBox.appendChild(
        card
      );
    }
  );

}
  results.classList.remove(
    "hidden"
  );
}


function formatBytes(bytes) {

  if (bytes < 1024)
    return `${bytes} B`;


  if (
    bytes <
    1024 * 1024
  )

    return `${(
      bytes / 1024
    ).toFixed(1)} KB`;


  return `${(
    bytes /
    (1024 * 1024)
  ).toFixed(1)} MB`;
}